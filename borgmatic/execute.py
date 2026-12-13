import collections
import contextlib
import enum
import itertools
import json
import locale
import logging
import os
import select
import subprocess
import textwrap
import time

import psutil

import borgmatic.descriptor
import borgmatic.logger

logger = logging.getLogger(__name__)


ERROR_OUTPUT_MAX_LINE_COUNT = 25
BORG_ERROR_EXIT_CODE_START = 2
BORG_ERROR_EXIT_CODE_END = 99

# See https://borgbackup.readthedocs.io/en/stable/internals/frontends.html#message-ids
BORG_WARNING_EXIT_CODES_TREATED_AS_ERRORS = {101, 102, 104, 105, 106}


class Exit_status(enum.Enum):
    STILL_RUNNING = 1
    SUCCESS = 2
    WARNING = 3
    ERROR = 4


def command_is_borg(command, borg_local_path):
    '''
    Given a command as a sequence and the Borg local path, return whether that command is a call to
    Borg.
    '''
    parsed_command = command.split(' ', 1) if isinstance(command, str) else command

    if not parsed_command:
        return False

    return bool(borg_local_path and parsed_command[0] == borg_local_path)


BORG_EXIT_CODE_TO_DESCRIPTION = {
    100: 'File changed while we backed it up',
    101: 'Include pattern never matched',
    102: 'General backup issue',
    103: 'File type or inode changed while we backed it up',
    104: 'Backup OS issue',
    105: 'Backup permission issue',
    106: 'Backup IO issue',
    107: 'Backup file not found',
}


def interpret_exit_code(command, exit_code, borg_local_path=None, borg_exit_codes=None):  # noqa: PLR0911
    '''
    Return an Exit_status value (e.g. SUCCESS, ERROR, or WARNING) based on interpreting the given
    exit code. If a Borg local path is given and matches the process' command, then interpret the
    exit code based on Borg's documented exit code semantics. And if Borg exit codes are given as a
    sequence of exit code configuration dicts, then take those configured preferences into account.
    '''
    if exit_code is None:
        return Exit_status.STILL_RUNNING

    if exit_code == 0:
        return Exit_status.SUCCESS

    if not command_is_borg(command, borg_local_path):
        return Exit_status.ERROR

    description = BORG_EXIT_CODE_TO_DESCRIPTION.get(exit_code)
    description_parenthetical = f' ({description})' if description else ''

    # First try looking for the exit code in the borg_exit_codes configuration.
    for entry in borg_exit_codes or ():
        if entry.get('code') == exit_code:
            treat_as = entry.get('treat_as')

            if treat_as == 'error':
                logger.error(
                    f'Treating exit code {exit_code}{description_parenthetical} as an error, as per configuration',
                )
                return Exit_status.ERROR

            if treat_as == 'warning':
                logger.warning(
                    f'Treating exit code {exit_code}{description_parenthetical} as a warning, as per configuration',
                )
                return Exit_status.WARNING

    # If the exit code doesn't have explicit configuration, then fall back to the default
    # behavior of treating Borg errors as errors and some Borg warnings as errors.
    if exit_code in BORG_WARNING_EXIT_CODES_TREATED_AS_ERRORS:
        logger.error(
            f'Treating exit code {exit_code}{description_parenthetical} as an error, as per borgmatic defaults',
        )

        return Exit_status.ERROR

    if exit_code < 0 or (
        exit_code >= BORG_ERROR_EXIT_CODE_START and exit_code <= BORG_ERROR_EXIT_CODE_END
    ):
        return Exit_status.ERROR

    logger.warning(
        f'Treating exit code {exit_code}{description_parenthetical} as a warning, as per borgmatic defaults',
    )
    return Exit_status.WARNING


def command_for_process(process):
    '''
    Given a process as an instance of subprocess.Popen, return the command string that was used to
    invoke it.
    '''
    return process.args if isinstance(process.args, str) else ' '.join(process.args)


def output_buffers_for_process(process, exclude_stdouts):
    '''
    Given a process as an instance of subprocess.Popen and a sequence of stdouts to exclude, return
    the process stdout and stderr as a tuple—but exclude the stdout if it's in the given stdouts to
    exclude.
    '''
    return tuple(
        buffer for buffer in (process.stdout, process.stderr) if buffer not in exclude_stdouts
    )


BORG_LOG_LEVEL_ELEVATION_THRESHOLD = 10


def borg_json_log_line_to_record(line, log_level):
    '''
    Given a single Borg "--log-json"-style log line and a log level, return the line converted to a
    logging.LogRecord instance. Return None if the line can't be parsed as JSON.

    If Borg provides a log level in its JSON, prefer logging at that level. But if Borg doesn't
    provide a log level—or the log level given to this function is just a little bit higher than
    Borg's—elevate to that level. This supports use cases like elevating Borg's INFO level logs to
    borgmatic's custom ANSWER level so that requested data shows up even at the default verbosity.
    '''
    with contextlib.suppress(json.JSONDecodeError, TypeError, KeyError, AttributeError):
        log_data = json.loads(line)
        log_type = log_data.get('type')

        if log_type == 'log_message':
            borg_log_level = logging._nameToLevel.get(log_data.get('levelname'))
            log_level_delta = 0 if log_level is None else log_level - borg_log_level

            if log_level_delta > 0 and log_level_delta < BORG_LOG_LEVEL_ELEVATION_THRESHOLD:
                return logging.makeLogRecord(
                    dict(
                        levelno=log_level,
                        created=log_data.get('time'),
                        msg=log_data.get('message'),
                        msgid=log_data.get('msgid'),
                        levelname=logging.getLevelName(log_level),
                        name=log_data.get('name'),
                    )
                )

            return logging.makeLogRecord(
                dict(
                    levelno=borg_log_level,
                    created=log_data.get('time'),
                    msg=log_data.get('message'),
                    msgid=log_data.get('msgid'),
                    levelname=log_data.get('levelname'),
                    name=log_data.get('name'),
                )
            )

        if log_type == 'file_status':
            return logging.makeLogRecord(
                dict(
                    levelno=log_level,
                    created=time.time(),
                    msg=f'{log_data.get("status")} {log_data.get("path")}',
                    msgid=log_data.get('msgid'),
                    levelname=logging.getLevelName(log_level),
                    name='borg.file_status',
                )
            )

    return None


def log_line_to_record(line, log_level):
    '''
    Given a log data dict for a single Borg log entry and a log level, return it converted to a
    logging.LogRecord instance.
    '''
    return logging.makeLogRecord(
        dict(
            msg=line,
            levelno=log_level,
            levelname=logging.getLevelName(log_level),
        )
    )


def parse_log_line(line, log_level, elevate_stderr, borg_local_path, command):
    '''
    Given a raw output line from an external program, whether this line came from stderr and should
    be elevated to error/warning, the Borg local path, and the command as a sequence, return a
    logging.LogRecord instance containing its parsed data.

    If the command being run is Borg, and the log line is JSON-formatted log data, then grab the log
    level from it and log the parsed JSON to be consumed later by a Python logging.Formatter.

    But for non-Borg commands, elevate stderr-sourced logs to ERROR. The one exception is if the log
    came from stderr and the string "warning:" appears at the start of the log line. In that case,
    just elevate the log level to a WARN.
    '''
    if command_is_borg(command, borg_local_path):
        log_record = borg_json_log_line_to_record(line, log_level)

        if log_record:
            return log_record

    if elevate_stderr:
        return log_line_to_record(
            line, logging.WARNING if line.lower().startswith('warning:') else logging.ERROR
        )

    return log_line_to_record(line, log_level)


def handle_log_record(log_record, last_lines=None):
    '''
    Given a log record to be logged and a rolling list of last lines, append the record's message to
    the last lines (if given and the log level, if set, is warning or above). Then (if the log level is
    not None), log the record.

    Return the log record.
    '''
    log_message = log_record.getMessage()

    # Filter what goes into the last lines to avoid obscuring warnings and errors with lots of
    # extraneous logs.
    if last_lines is not None and log_record.levelno and log_record.levelno >= logging.WARNING:
        last_lines.append(log_message)

        if len(last_lines) > ERROR_OUTPUT_MAX_LINE_COUNT:
            last_lines.pop(0)

    if log_record.levelno is not None:
        logger.handle(log_record)

    return log_record


READ_CHUNK_SIZE = 4096
READ_RAW_BYTES_CHUNK_SIZE = 65536


def read_lines(buffer, process, line_separator='\n'):
    '''
    Given a Python buffer (like stdout) ready for reading, its process, and a line separator,
    repeatedly yield a tuple of (decoded) lines from the buffer until it reaches EOF.

    It is assumed that this function's generator is used in conjunction with an external
    select.poll() call to know when to read more lines. Otherwise, the generator will busywait if
    it's called in a tight loop.
    '''
    data = b''
    encoded_separator = line_separator.encode()
    separator_size = len(encoded_separator)
    encoding = locale.getpreferredencoding()

    while True:
        chunk = os.read(buffer.fileno(), READ_CHUNK_SIZE)

        # If we've reached EOF, there will never be anything more to read.
        if not chunk:
            break

        data += chunk
        lines = []

        # Split the data into lines, holding back anything leftover that might
        # be a partial line.
        while True:
            separator_position = data.find(encoded_separator)

            if separator_position == -1:
                break

            lines.append(data[:separator_position].decode(encoding))
            data = data[separator_position + separator_size :]

        yield tuple(lines)

    # Yield any leftover data from the end of the buffer.
    if data:
        yield (data.decode(encoding).rstrip(),)


def read_byte_chunks(buffer, process):
    '''
    Given a Python buffer (like stdout) ready for reading and its process repeatedly yield a tuple
    of raw byte chunks from the buffer until it reaches EOF.

    It is assumed that this function's generator is used in conjunction with an external
    select.poll() call to know when to read more chunks. Otherwise, the generator will busywait if
    it's called in a tight loop.
    '''
    while True:
        chunk = os.read(buffer.fileno(), READ_RAW_BYTES_CHUNK_SIZE)

        # If we've reached EOF, there will never be anything more to read.
        if not chunk:
            break

        yield (chunk,)


Buffer_reader = collections.namedtuple(
    'Buffer_reader',
    ('lines', 'process', 'raw'),
    defaults=(False,),
)


# The killed flag tracks whether the process was killed by borgmatic, not whether it was killed by
# something else.
Process_metadata = collections.namedtuple(
    'Process_metadata',
    ('last_lines', 'capture', 'killed'),
    defaults=(False,),
)


BUFFER_POLL_TIMEOUT_MILLISECONDS = 500


def log_buffer_lines(
    buffer_readers,
    process_metadatas,
    output_log_level,
    borg_local_path,
    capture_stderr=False,
):
    '''
    Given a dict from buffer object to Buffer_reader, a dict from subprocess.Popen() instance to
    Process_metadata instance, a requested output log level for stdout, Borg's local path, whether
    to capture stderr, and a function to read lines or byte chunks, read and log any ready output
    lines from the buffers. Additionally, for any log records with a log level the same as the
    output log level, yield those log messages for capture.

    This function just does one "turn of the crank" of logging buffer output. It is intended to be
    called repeatedly to continue to process buffers.
    '''
    if not buffer_readers:
        return

    poll = select.poll()
    file_descriptor_to_buffer = {buffer.fileno(): buffer for buffer in buffer_readers}

    for file_descriptor in file_descriptor_to_buffer:
        poll.register(file_descriptor, select.POLLIN)

    for ready_buffer in (
        file_descriptor_to_buffer[file_descriptor]
        for file_descriptor, _ in poll.poll(BUFFER_POLL_TIMEOUT_MILLISECONDS)
    ):
        reader = buffer_readers[ready_buffer]

        try:
            lines = next(reader.lines)
        except StopIteration:
            # This buffer has reached EOF, so now it's dead to us.
            del buffer_readers[ready_buffer]
            continue

        for line in lines:
            if not line or not reader.process:
                continue

            # If we're dealing in raw bytes, bypass the logging machinery altogether, because it'll
            # convert the data to a string.
            if reader.raw:
                yield line
                continue

            # Keep the last few lines of output in case the process errors and we need the
            # output for the exception below.
            log_record = handle_log_record(
                parse_log_line(
                    line=line,
                    log_level=output_log_level,
                    elevate_stderr=(ready_buffer == reader.process.stderr and not capture_stderr),
                    borg_local_path=borg_local_path,
                    command=reader.process.args,
                ),
                last_lines=process_metadatas[reader.process].last_lines,
            )

            if (
                log_record.levelno is None or log_record.levelno == output_log_level
            ) and process_metadatas[reader.process].capture:
                yield log_record.getMessage()


def raise_for_process_errors(
    buffer_readers,
    process_metadatas,
    output_log_level,
    borg_local_path,
    borg_exit_codes,
    capture_stderr=False,
):
    '''
    Given a dict from buffer object to Buffer_reader, a dict from subprocess.Popen() instance to
    Process_metadata instance, a requested output log level for stdout, Borg's local path, a
    sequence of exit code configuration dicts, and whether to capture stderr, check the given
    processes for error or warning exit codes. If found, vent or kill any running processes and
    drain any remaining buffer lines. In the case of an error exit code, raise.  In the case of
    warning, return Exit_status.WARNING. Otherwise, return None.
    '''
    result_status = None

    for process, process_metadata in process_metadatas.items():
        exit_code = process.poll() if buffer_readers else process.wait()

        # The "killed" check prevents us from interpreting the exit code of a process we killed
        # ourselves in a previous call to raise_for_process_errors(). This avoids interpreting a
        # SIGKILL exit code as an error even if, for instance, we originally killed the process due
        # to a warning.
        if exit_code is None or process_metadata.killed:
            continue

        exit_status = interpret_exit_code(process.args, exit_code, borg_local_path, borg_exit_codes)

        if exit_status not in {Exit_status.ERROR, Exit_status.WARNING}:
            continue

        # Something has gone wrong. So vent each process' output buffer to prevent it from
        # hanging. And then kill the process.
        for other_process, other_process_metadata in process_metadatas.items():
            # The "killed" check prevents us from killing the same process twice, which makes the
            # behavior deterministic for tests.
            if other_process.poll() is not None or other_process_metadata.killed:
                continue

            if other_process.stdout:
                other_process.stdout.read(0)

            # Also kill child processes so they don't hang onto shared file descriptors and
            # cause the draining below to hang.
            for child in psutil.Process(other_process.pid).children(recursive=True):
                child.kill()

            other_process.kill()

            # Updating this dict during iteration like this should be safe. An insert or delete
            # however would not be safe.
            process_metadatas[other_process] = other_process_metadata._replace(killed=True)

        if exit_status == Exit_status.WARNING:
            result_status = Exit_status.WARNING
            continue

        # Drain and log remaining buffer lines, so no output gets lost. But swallow captured output,
        # since we're raising below instead of yielding captured lines.
        tuple(
            log_remaining_buffer_lines(
                buffer_readers, process_metadatas, output_log_level, borg_local_path, capture_stderr
            )
        )
        last_lines = process_metadata.last_lines

        # If an error occurs, include its output in the raised exception so that we don't
        # inadvertently hide error output.
        if len(last_lines) >= ERROR_OUTPUT_MAX_LINE_COUNT:
            last_lines.insert(0, '...')

        raise subprocess.CalledProcessError(
            exit_code,
            command_for_process(process),
            '\n'.join(last_lines),
        )

    return result_status


def log_remaining_buffer_lines(
    buffer_readers, process_metadatas, output_log_level, borg_local_path, capture_stderr=False
):
    '''
    Given a dict from buffer object to Buffer_reader, a dict from subprocess.Popen() instance to
    Process_metadata instance, a requested output log level for stdout, Borg's local path, and
    whether to capture stderr, drain and log any remaining output lines from the buffers until
    they're empty. Additionally, for any log records with a log level the same as the output log
    level, yield those log messages for capture.

    The main difference between this function and log_buffer_lines() is that this one doesn't just
    do one "turn of the crank" of logging buffer output; it completely drains any remaining output.
    '''
    for output_buffer, reader in buffer_readers.items():
        if not reader.process:
            continue

        for lines in reader.lines:
            for line in lines:
                # If we're dealing in raw bytes, bypass the logging machinery altogether, because
                # it'll convert the data to a string.
                if reader.raw:
                    yield line
                    continue

                log_record = handle_log_record(
                    parse_log_line(
                        line=line.rstrip(),
                        log_level=output_log_level,
                        elevate_stderr=(
                            output_buffer == reader.process.stderr and not capture_stderr
                        ),
                        borg_local_path=borg_local_path,
                        command=reader.process.args,
                    ),
                    last_lines=process_metadatas[reader.process].last_lines,
                )

                if (
                    log_record.levelno is None or log_record.levelno == output_log_level
                ) and process_metadatas[reader.process].capture:
                    yield log_record.getMessage()


ALL_STREAM_PROCESSES_EXITED = object()


def log_outputs(
    main_process,
    stream_processes,
    exclude_stdouts,
    output_log_level,
    borg_local_path,
    borg_exit_codes,
    capture_stderr=False,
    output_raw_bytes=False,
):
    '''
    Given a subprocess.Popen() main process and a sequence of subprocess.Popen() instances for
    related stream processes, log the outputs (stderr and stdout). Use the requested output log
    level for stdout, but always log stderr to the ERROR log level. Additionally, raise a
    CalledProcessError if a process exits with an error (or a warning for exit code 1, if that
    process does not match the Borg local path).

    If the output log level is None, then instead of logging, capture the output for the main
    process given and yield it one line at a time (or as raw byte chunks if output raw bytes is
    True). This includes stderr if capture stderr is set. But if the output log level is not None,
    don't yield anything.

    One exception to that: If stream processes are given, then yield an ALL_STREAM_PROCESSES_EXITED
    sentinel once all stream processes have exited. This is so that callers can take action on
    stream processes finishing, even if the main process is still going.

    This yielding means that this function is a generator, and must be consumed in order to execute.

    Use the given Borg local path and exit code configuration to decide what's an error and what's a
    warning. If any stdouts are given to exclude, then for any matching processes, ignore those
    buffers. Also note that stdout for a process can be None if output is intentionally not
    captured, in which case it won't be logged.

    As part of cleanup and to prevent leaks prior to returning, this function closes any open file
    descriptors on the given processes.
    '''
    try:
        # Map from output buffer to Process_metadata instance.
        process_metadatas = {
            process: Process_metadata(last_lines=[], capture=False) for process in stream_processes
        }
        process_metadatas[main_process] = Process_metadata(last_lines=[], capture=True)
        all_stream_processes_exited = False

        # Map from buffer to Buffer_reader instance.
        buffer_readers = {
            buffer: Buffer_reader(read_byte_chunks(buffer, process), process, raw=True)
            if output_raw_bytes and process_metadatas[process].capture and buffer == process.stdout
            else Buffer_reader(read_lines(buffer, process), process, raw=False)
            for process in process_metadatas
            if process.stdout or process.stderr
            for buffer in output_buffers_for_process(process, exclude_stdouts)
        }

        # For tracking buffers that we've added for venting to buffer_readers below. This prevents a
        # buffer from getting added here, removed in log_buffer_lines(), added again here, and so on. If
        # it's added and vented once, that's sufficient.
        seen_buffers = set(buffer_readers)

        # Log output lines for each process until they all exit or one errors.
        while True:
            yield from log_buffer_lines(
                buffer_readers,
                process_metadatas,
                output_log_level,
                borg_local_path,
                capture_stderr,
            )

            # The main process has exited, but it might be a pipe destination for other processes (pipe
            # sources) waiting to be read from. So as a measure to prevent hangs, vent previously
            # excluded outputs of stream processes when the main process (the pipe consumer) exits. Note
            # that this can cause a substantial read and discard, e.g. if a "borg extract" is one of the
            # stream processes.
            if main_process.poll() is not None:
                for stream_process in stream_processes:
                    if (
                        stream_process.poll() is None
                        and stream_process.stdout
                        and stream_process.stdout not in seen_buffers
                    ):
                        # Add the process's output to buffer_readers to ensure it'll get read.
                        seen_buffers.add(stream_process.stdout)
                        buffer_readers[stream_process.stdout] = Buffer_reader(
                            read_lines(stream_process.stdout, stream_process),
                            stream_process,
                            raw=False,
                        )

            if (
                raise_for_process_errors(
                    buffer_readers,
                    process_metadatas,
                    output_log_level,
                    borg_local_path,
                    borg_exit_codes,
                    capture_stderr,
                )
                == Exit_status.WARNING
            ):
                break

            if (
                stream_processes
                and not all_stream_processes_exited
                and all(process.poll() is not None for process in stream_processes)
            ):
                all_stream_processes_exited = True
                yield ALL_STREAM_PROCESSES_EXITED

            if all(process.poll() is not None for process in process_metadatas):
                break

        # Now that all processes have exited, drain and consume any last output.
        yield from log_remaining_buffer_lines(
            buffer_readers, process_metadatas, output_log_level, borg_local_path, capture_stderr
        )

        # Raise for any process errors again to handle the edge case where a process has exited after
        # our last check.
        raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level,
            borg_local_path,
            borg_exit_codes,
            capture_stderr,
        )
    finally:
        borgmatic.descriptor.close_process_file_descriptors((main_process, *stream_processes))


SECRET_COMMAND_FLAG_NAMES = {'--password'}


def mask_command_secrets(full_command):
    '''
    Given a command as a sequence, mask secret values for flags like "--password" in preparation for
    logging.
    '''
    masked_command = []
    previous_piece = None

    for piece in full_command:
        masked_command.append('***' if previous_piece in SECRET_COMMAND_FLAG_NAMES else piece)
        previous_piece = piece

    return tuple(masked_command)


MAX_LOGGED_COMMAND_LENGTH = 1000


PREFIXES_OF_ENVIRONMENT_VARIABLES_TO_LOG = ('BORG_', 'PG', 'MARIADB_', 'MYSQL_')


def log_command(full_command, input_file=None, output_file=None, environment=None):
    '''
    Log the given command (a sequence of command/argument strings), along with its input/output file
    paths and extra environment variables (with omitted values in case they contain passwords).
    '''
    logger.debug(
        textwrap.shorten(
            ' '.join(
                tuple(
                    f'{key}=***'
                    for key in (environment or {})
                    if any(
                        key.startswith(prefix)
                        for prefix in PREFIXES_OF_ENVIRONMENT_VARIABLES_TO_LOG
                    )
                )
                + mask_command_secrets(full_command),
            ),
            width=MAX_LOGGED_COMMAND_LENGTH,
            placeholder=' ...',
        )
        + (f" < {getattr(input_file, 'name', input_file)}" if input_file else '')
        + (f" > {getattr(output_file, 'name', output_file)}" if output_file else ''),
    )


# A sentinel passed as an output file to execute_command() to indicate that the command's output
# should be allowed to flow through to stdout without being captured for logging. Useful for
# commands with interactive prompts or those that mess directly with the console.
DO_NOT_CAPTURE = object()


def execute_command(
    full_command,
    output_log_level=logging.INFO,
    output_file=None,
    input_file=None,
    shell=False,
    environment=None,
    working_directory=None,
    borg_local_path=None,
    borg_exit_codes=None,
    run_to_completion=True,
    # Necessary for passing credentials via anonymous pipe, file descriptors from the Btrfs hook,
    # etc.
    close_fds=False,
):
    '''
    Execute the given command (a sequence of command/argument strings) and log its stdout output at
    the given log level. If an open output file object is given, then write stdout to the file and
    only log stderr. If an open input file object is given, then read stdin from the file. If shell
    is True, execute the command within a shell. If an environment variables dict is given, then
    pass it into the command. If a working directory is given, use that as the present working
    directory when running the command. If a Borg local path is given, and the command matches it
    (regardless of arguments), treat exit code 1 as a warning instead of an error. But if Borg exit
    codes are given as a sequence of exit code configuration dicts, then use that configuration to
    decide what's an error and what's a warning. If run to completion is False, then return the
    process for the command without executing it to completion. Note that in this case, the caller
    is responsible for draining and closing both stdout and stderr from the returned process
    (typically via log_outputs()).

    Raise subprocesses.CalledProcessError if an error occurs while running the command.
    '''
    log_command(full_command, input_file, output_file, environment)
    do_not_capture = bool(output_file is DO_NOT_CAPTURE)
    command = ' '.join(full_command) if shell else full_command

    try:
        process = subprocess.Popen(  # noqa: S603
            command,
            stdin=input_file,
            stdout=None if do_not_capture else (output_file or subprocess.PIPE),
            stderr=None if do_not_capture else subprocess.PIPE,
            shell=shell,
            env=environment,
            cwd=working_directory,
            close_fds=close_fds,
        )
    finally:
        # Now that we've passed any file descriptors referenced in the command or environment
        # variables to the new process, we can close our end of those file descriptors to avoid
        # leaking them.
        borgmatic.descriptor.close_file_descriptors(
            itertools.chain(full_command, (environment or {}).values())
        )

    if not run_to_completion:
        return process

    with borgmatic.logger.Log_prefix(None):  # Log command output without any prefix.
        tuple(
            log_outputs(
                main_process=process,
                stream_processes=(),
                exclude_stdouts=(input_file, output_file),
                output_log_level=output_log_level,
                borg_local_path=borg_local_path,
                borg_exit_codes=borg_exit_codes,
            )
        )

    return None


def execute_command_and_capture_output(
    full_command,
    output_log_level=None,
    input_file=None,
    capture_stderr=False,
    shell=False,
    environment=None,
    working_directory=None,
    borg_local_path=None,
    borg_exit_codes=None,
    # Necessary for passing credentials via anonymous pipe, file descriptors from the Btrfs hook,
    # etc.
    close_fds=False,
):
    '''
    Execute the given command (a sequence of command/argument strings), capturing and returning its
    output (stdout) as a generator that yields one line at a time. The generator must be consumed in
    order for the called command to execute.

    If an output log level is given, then instead of suppressing log output, also output the
    captured lines at the given log level.  If an input file descriptor is given, then pipe it to
    the command's stdin. If capture stderr is True, then capture stderr in addition to stdout. If
    shell is True, execute the command within a shell. If an environment variables dict is given,
    then pass it into the command. If a working directory is given, use that as the present working
    directory when running the command. If a Borg local path is given, and the command matches it
    (regardless of arguments), treat exit code 1 as a warning instead of an error. But if Borg exit
    codes are given as a sequence of exit code configuration dicts, then use that configuration to
    decide what's an error and what's a warning.

    Raise subprocesses.CalledProcessError if an error occurs while running the command.
    '''
    log_command(full_command, input_file, environment=environment)
    command = ' '.join(full_command) if shell else full_command

    try:
        try:
            process = subprocess.Popen(  # noqa: S603
                command,
                stdin=input_file,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
                if capture_stderr or command_is_borg(command, borg_local_path)
                else None,
                shell=shell,
                env=environment,
                cwd=working_directory,
                close_fds=close_fds,
            )
        finally:
            # Now that we've passed any file descriptors referenced in the command or environment
            # variables to the new process, we can close our end of those file descriptors to avoid
            # leaking them.
            borgmatic.descriptor.close_file_descriptors(
                itertools.chain(full_command, (environment or {}).values())
            )
    except subprocess.CalledProcessError as error:
        if (
            interpret_exit_code(command, error.returncode, borg_local_path, borg_exit_codes)
            == Exit_status.ERROR
        ):
            raise

        if error.output is not None:
            yield from iter(error.output.decode(locale.getpreferredencoding()).splitlines())

        return

    with borgmatic.logger.Log_prefix(None):  # Log command output without any prefix.
        yield from log_outputs(
            main_process=process,
            stream_processes=(),
            exclude_stdouts=(input_file,),
            output_log_level=output_log_level,
            borg_local_path=borg_local_path,
            borg_exit_codes=borg_exit_codes,
            capture_stderr=capture_stderr,
        )


def execute_command_with_processes(
    full_command,
    processes,
    output_log_level=logging.INFO,
    output_file=None,
    input_file=None,
    shell=False,
    environment=None,
    working_directory=None,
    borg_local_path=None,
    borg_exit_codes=None,
    # Necessary for passing credentials via anonymous pipe, file descriptors from the Btrfs hook,
    # etc.
    close_fds=False,
):
    '''
    Execute the given command (a sequence of command/argument strings) and log its stdout output at
    the given log level. Simultaneously, continue to poll one or more active processes so that they
    run as well. This is useful, for instance, for processes that are streaming output to a named
    pipe that the given command is consuming from.

    If an open output file object is given, then write stdout to the file and only log stderr. But
    if output log level is None, instead suppress logging and return the captured output for (only)
    the given command as a generator that yields one line at a time. The generator must be consumed
    in order for the called command to execute—regardless of the output log level.

    One exception to that: If additional processes are given, then yield an
    ALL_STREAM_PROCESSES_EXITED sentinel once all of those processes have exited. This is so that
    callers can take action on stream processes finishing, even if the main process is still going.

    If an open input file object is given, then read stdin from the file. If shell is True, execute
    the command within a shell. If an environment variables dict is given, then pass it into the
    command. If a working directory is given, use that as the present working directory when running
    the command. If a Borg local path is given, then for any matching command or process (regardless
    of arguments), treat exit code 1 as a warning instead of an error. But if Borg exit codes are
    given as a sequence of exit code configuration dicts, then use that configuration to decide
    what's an error and what's a warning.

    Raise subprocesses.CalledProcessError if an error occurs while running the command or in the
    upstream process.
    '''
    log_command(full_command, input_file, output_file, environment)
    do_not_capture = bool(output_file is DO_NOT_CAPTURE)
    command = ' '.join(full_command) if shell else full_command

    try:
        try:
            command_process = subprocess.Popen(  # noqa: S603
                command,
                stdin=input_file,
                stdout=None if do_not_capture else (output_file or subprocess.PIPE),
                stderr=None if do_not_capture else subprocess.PIPE,
                shell=shell,
                env=environment,
                cwd=working_directory,
                close_fds=close_fds,
            )
        finally:
            # Now that we've passed any file descriptors referenced in the command or environment
            # variables to the new process, we can close our end of those file descriptors to avoid
            # leaking them.
            borgmatic.descriptor.close_file_descriptors(
                itertools.chain(full_command, (environment or {}).values())
            )
    except (subprocess.CalledProcessError, OSError):
        # Something has gone wrong. So vent each process' output buffer to prevent it from hanging.
        # And then kill the process and its children.
        for process in processes:
            if process.poll() is None:
                if process.stdout:
                    process.stdout.read(0)

                for child in psutil.Process(process.pid).children(recursive=True):
                    child.kill()

                process.kill()

        borgmatic.descriptor.close_process_file_descriptors(processes)

        raise

    with borgmatic.logger.Log_prefix(None):  # Log command output without any prefix.
        yield from log_outputs(
            main_process=command_process,
            stream_processes=processes,
            exclude_stdouts=(input_file, output_file),
            output_log_level=output_log_level,
            borg_local_path=borg_local_path,
            borg_exit_codes=borg_exit_codes,
        )


NO_MORE_CHUNKS = object()


class Generator_reader:
    '''
    An adapter that takes as input a generator of chunked byte data, e.g. as yielded by
    log_outputs(), and exposes a file-like object with a read() function to progressively consume
    that data regardless of chunk boundaries. This is useful when running a command that produces
    byte output and then sending that byte data to something that expects a file-like object.

    Also works as a context manager. Example:

        with borgmatic.execute.Generator_reader(chunks) as reader:
            do_something_that_expects_a_file_object(reader)

    With that context manager in place, the reader automatically drains the chunks generator upon
    exiting the wrapped code block.
    '''

    def __init__(self, chunks):
        self.chunks = chunks
        self.buffer = []
        self.buffer_size = 0

    def __enter__(self):
        return self

    def read(self, size=-1):
        '''
        Given an optional total size in bytes to read, accumulate chunks from the generator into a
        buffer until we've got enough data to satisfy the requested read size. Return the result as
        a combined buffer of bytes. If there are remaining unread bytes, save them for the next read
        request.
        '''
        while size < 0 or self.buffer_size < size:
            chunk = next(self.chunks, NO_MORE_CHUNKS)

            if chunk is NO_MORE_CHUNKS:
                break

            self.buffer.append(chunk)
            self.buffer_size += len(self.buffer[-1])

        joined_buffer = b''.join(self.buffer)
        requested_size = len(joined_buffer) if size < 0 else size

        # Return exactly the requested read size worth of data and save the rest for later.
        self.buffer = [joined_buffer[requested_size:]]
        self.buffer_size = len(self.buffer[-1])

        return joined_buffer[:requested_size]

    def __exit__(self, exception_type, exception, traceback):
        '''
        On context manager exit, drain the rest of the generator.
        '''
        self.close()

    def close(self):
        '''
        On close, drain the rest of the generator.
        '''
        for _ in self.chunks:
            pass
