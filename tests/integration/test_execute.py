import logging
import subprocess
import sys

import pytest
from flexmock import flexmock

from borgmatic import execute as module


def test_read_lines_yields_single_line():
    process = subprocess.Popen(['echo', 'hi'], stdout=subprocess.PIPE)

    assert tuple(module.read_lines(process.stdout, process)) == (('hi',),)


def test_read_lines_yields_single_line_longer_than_chunk_size():
    process = subprocess.Popen(
        ['echo', 'this line is longer than the chunk size'], stdout=subprocess.PIPE
    )

    assert tuple(flexmock(module, READ_CHUNK_SIZE=16).read_lines(process.stdout, process)) == (
        (),
        (),
        ('this line is longer than the chunk size',),
    )


def test_read_lines_yields_single_line_with_multibyte_unicode_character_spanning_chunk_boundary():
    # In case it's not clear, "ñ" is a multi-byte UTF-8 character. The "a" shifts it over one byte
    # so it straddles the chunk boundary.
    process = subprocess.Popen(['echo', 'aññññññññññññññññññññññññññññññ'], stdout=subprocess.PIPE)

    assert tuple(flexmock(module, READ_CHUNK_SIZE=16).read_lines(process.stdout, process)) == (
        (),
        (),
        (),
        ('aññññññññññññññññññññññññññññññ',),
    )


def test_read_lines_yields_multiple_lines():
    process = subprocess.Popen(['echo', 'hi\nthere'], stdout=subprocess.PIPE)

    assert tuple(module.read_lines(process.stdout, process)) == (('hi', 'there'),)


def test_read_lines_yields_multiple_lines_plus_partial_line():
    process = subprocess.Popen(['echo', '-n', 'hi\nthere\npartial'], stdout=subprocess.PIPE)

    assert tuple(module.read_lines(process.stdout, process)) == (('hi', 'there'), ('partial',))


def test_read_lines_with_longer_running_process_yields_many_lines():
    process = subprocess.Popen(
        [
            sys.executable,
            '-c',
            "import random, string; print('\\n'.join(random.choice(string.ascii_letters) for _ in range(1000)))",
        ],
        stdout=subprocess.PIPE,
    )

    assert tuple(module.read_lines(process.stdout, process))


def test_read_lines_yields_nothing():
    process = subprocess.Popen(['echo', '-n'], stdout=subprocess.PIPE)

    assert tuple(module.read_lines(process.stdout, process)) == ()


def test_read_lines_uses_system_locale_when_decoding_output():
    flexmock(module.locale).should_receive('getpreferredencoding').and_return('ISO-8859-1')
    process = subprocess.Popen(['echo', b'\xc4pple'], stdout=subprocess.PIPE)

    assert tuple(module.read_lines(process.stdout, process)) == (('\xc4pple',),)


def test_read_byte_chunks_reads_single_chunk():
    process = subprocess.Popen(['echo', 'hi'], stdout=subprocess.PIPE)

    assert tuple(module.read_byte_chunks(process.stdout, process)) == ((b'hi\n',),)


def test_read_byte_chunks_yields_data_longer_than_chunk_size():
    process = subprocess.Popen(
        ['echo', 'this line is longer than the chunk size'], stdout=subprocess.PIPE
    )

    assert tuple(
        flexmock(module, READ_RAW_BYTES_CHUNK_SIZE=16).read_byte_chunks(process.stdout, process)
    ) == (
        (b'this line is lon',),
        (b'ger than the chu',),
        (b'nk size\n',),
    )


def test_read_byte_chunks_with_longer_running_process_yields_many_lines():
    process = subprocess.Popen(
        [
            sys.executable,
            '-c',
            "import random, string; print('\\n'.join(random.choice(string.ascii_letters) for _ in range(1000)))",
        ],
        stdout=subprocess.PIPE,
    )

    assert tuple(module.read_byte_chunks(process.stdout, process))


def test_read_byte_chunks_yields_nothing():
    process = subprocess.Popen(['echo', '-n'], stdout=subprocess.PIPE)

    assert tuple(module.read_byte_chunks(process.stdout, process)) == ()


def test_log_outputs_logs_each_line_separately():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    hi_record = flexmock(
        msg='hi',
        levelno=logging.INFO,
        levelname='INFO',
        getMessage=lambda: 'hi',
    )
    flexmock(module).should_receive('log_line_to_record').with_args('hi', logging.INFO).and_return(
        hi_record
    )
    flexmock(module.logger).should_receive('handle').with_args(hi_record).once()
    there_record = flexmock(
        msg='there',
        levelno=logging.INFO,
        levelname='INFO',
        getMessage=lambda: 'there',
    )
    flexmock(module).should_receive('log_line_to_record').with_args(
        'there', logging.INFO
    ).and_return(there_record)
    flexmock(module.logger).should_receive('handle').with_args(there_record).once()
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.SUCCESS)

    hi_process = subprocess.Popen(['echo', 'hi'], stdout=subprocess.PIPE)
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        hi_process,
        (),
    ).and_return((hi_process.stdout,))

    there_process = subprocess.Popen(['echo', 'there'], stdout=subprocess.PIPE)
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        there_process,
        (),
    ).and_return((there_process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    values = tuple(
        module.log_outputs(
            main_process=there_process,
            stream_processes=(hi_process,),
            exclude_stdouts=(),
            output_log_level=logging.INFO,
            borg_local_path='borg',
            borg_exit_codes=None,
        )
    )

    assert len(tuple(value for value in values if value is module.ALL_STREAM_PROCESSES_EXITED)) == 1
    assert tuple(value for value in values if value is not module.ALL_STREAM_PROCESSES_EXITED) == (
        'there',
    )


def test_log_outputs_with_output_raw_bytes_captures_last_process_stdout_as_bytes():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    hi_record = flexmock(
        msg='hi',
        levelno=logging.INFO,
        levelname='INFO',
        getMessage=lambda: 'hi',
    )
    flexmock(module).should_receive('log_line_to_record').with_args('hi', None).and_return(
        hi_record
    )
    flexmock(module.logger).should_receive('handle').with_args(hi_record).once()
    flexmock(module).should_receive('log_line_to_record').with_args('there', object).never()
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.SUCCESS)

    hi_process = subprocess.Popen(['echo', 'hi'], stdout=subprocess.PIPE)
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        hi_process,
        (),
    ).and_return((hi_process.stdout,))

    there_process = subprocess.Popen(['echo', 'there'], stdout=subprocess.PIPE)
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        there_process,
        (),
    ).and_return((there_process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    values = tuple(
        module.log_outputs(
            main_process=there_process,
            stream_processes=(hi_process,),
            exclude_stdouts=(),
            output_log_level=None,
            borg_local_path='borg',
            borg_exit_codes=None,
            output_raw_bytes=True,
        )
    )

    assert len(tuple(value for value in values if value is module.ALL_STREAM_PROCESSES_EXITED)) == 1
    assert tuple(value for value in values if value is not module.ALL_STREAM_PROCESSES_EXITED) == (
        b'there\n',
    )


def test_log_outputs_logs_stderr_as_error():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module).should_receive('log_line_to_record').with_args(str, logging.INFO).never()
    error_record = flexmock(
        msg='error',
        levelno=logging.ERROR,
        levelname='ERROR',
        getMessage=lambda: 'error',
    )
    flexmock(module).should_receive('log_line_to_record').with_args(
        'error', logging.ERROR
    ).and_return(error_record)
    flexmock(module.logger).should_receive('handle').with_args(error_record).once()

    echo_process = subprocess.Popen(
        'echo error >&2', stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        echo_process,
        (),
    ).and_return((echo_process.stdout, echo_process.stderr))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    assert (
        tuple(
            module.log_outputs(
                main_process=echo_process,
                stream_processes=(),
                exclude_stdouts=(),
                output_log_level=logging.INFO,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )
        == ()
    )


def test_log_outputs_skips_logs_for_process_with_none_stdout():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module).should_receive('log_line_to_record').with_args('hi', logging.INFO).never()
    there_record = flexmock(
        msg='there',
        levelno=logging.INFO,
        levelname='INFO',
        getMessage=lambda: 'there',
    )
    flexmock(module).should_receive('log_line_to_record').with_args(
        'there', logging.INFO
    ).and_return(there_record)
    flexmock(module.logger).should_receive('handle').with_args(there_record).once()
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.SUCCESS)

    hi_process = subprocess.Popen(['echo', 'hi'], stdout=None)
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        hi_process,
        (),
    ).and_return((hi_process.stdout,))

    there_process = subprocess.Popen(['echo', 'there'], stdout=subprocess.PIPE)
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        there_process,
        (),
    ).and_return((there_process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    values = tuple(
        module.log_outputs(
            main_process=there_process,
            stream_processes=(hi_process,),
            exclude_stdouts=(),
            output_log_level=logging.INFO,
            borg_local_path='borg',
            borg_exit_codes=None,
        )
    )

    assert len(tuple(value for value in values if value is module.ALL_STREAM_PROCESSES_EXITED)) == 1
    assert tuple(value for value in values if value is not module.ALL_STREAM_PROCESSES_EXITED) == (
        'there',
    )


def test_log_outputs_returns_output_without_logging_for_output_log_level_none():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log').never()
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.SUCCESS)

    hi_process = subprocess.Popen(['echo', 'hi'], stdout=subprocess.PIPE)
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        hi_process,
        (),
    ).and_return((hi_process.stdout,))

    there_process = subprocess.Popen(['echo', 'there'], stdout=subprocess.PIPE)
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        there_process,
        (),
    ).and_return((there_process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    values = tuple(
        module.log_outputs(
            main_process=there_process,
            stream_processes=(hi_process,),
            exclude_stdouts=(),
            output_log_level=None,
            borg_local_path='borg',
            borg_exit_codes=None,
        )
    )

    assert len(tuple(value for value in values if value is module.ALL_STREAM_PROCESSES_EXITED)) == 1
    assert tuple(value for value in values if value is not module.ALL_STREAM_PROCESSES_EXITED) == (
        'there',
    )


def test_log_outputs_includes_error_output_in_exception():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('command_for_process').and_return('grep')

    process = subprocess.Popen(['grep'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    flexmock(module).should_receive('output_buffers_for_process').and_return((process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    with pytest.raises(subprocess.CalledProcessError) as error:
        tuple(
            module.log_outputs(
                main_process=process,
                stream_processes=(),
                exclude_stdouts=(),
                output_log_level=logging.ERROR,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )

    assert error.value.output


def test_log_outputs_logs_multiline_error_output():
    '''
    Make sure that all error output lines get logged, not just (for instance) the first few lines
    of a process' traceback.
    '''
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('command_for_process').and_return('grep')

    process = subprocess.Popen(
        [sys.executable, '-c', 'foopydoo'],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    flexmock(module).should_receive('output_buffers_for_process').and_return((process.stdout,))
    flexmock(module.logger).should_call('handle').at_least().times(3)
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    with pytest.raises(subprocess.CalledProcessError):
        tuple(
            module.log_outputs(
                main_process=process,
                stream_processes=(),
                exclude_stdouts=(),
                output_log_level=logging.INFO,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )


def test_log_outputs_skips_error_output_in_exception_for_process_with_none_stdout():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('command_for_process').and_return('grep')

    process = subprocess.Popen(['grep'], stdout=None)
    flexmock(module).should_receive('output_buffers_for_process').and_return((process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    with pytest.raises(subprocess.CalledProcessError) as error:
        tuple(
            module.log_outputs(
                main_process=process,
                stream_processes=(),
                exclude_stdouts=(),
                output_log_level=logging.INFO,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )

    assert error.value.returncode == 2
    assert not error.value.output


def test_log_outputs_kills_other_processes_and_raises_when_one_errors():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('command_for_process').and_return('grep')

    process = subprocess.Popen(['grep'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        ['grep'],
        None,
        'borg',
        None,
    ).and_return(module.Exit_status.SUCCESS)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        ['grep'],
        2,
        'borg',
        None,
    ).and_return(module.Exit_status.ERROR)
    other_process = subprocess.Popen(
        ['sleep', '20'],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    flexmock(module).should_receive('interpret_exit_code').with_args(
        ['sleep', '20'],
        None,
        'borg',
        None,
    ).and_return(module.Exit_status.SUCCESS)
    flexmock(module).should_receive('output_buffers_for_process').with_args(process, ()).and_return(
        (process.stdout,),
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        other_process,
        (),
    ).and_return((other_process.stdout,))
    flexmock(other_process).should_call('kill').once()
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    with pytest.raises(subprocess.CalledProcessError) as error:
        tuple(
            module.log_outputs(
                main_process=other_process,
                stream_processes=(process,),
                exclude_stdouts=(),
                output_log_level=logging.ERROR,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )

    assert error.value.returncode == 2
    assert error.value.output


def test_log_outputs_kills_other_processes_and_returns_when_one_exits_with_warning():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('command_for_process').and_return('grep')

    process = subprocess.Popen(['grep'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        ['grep'],
        2,
        'borg',
        None,
    ).and_return(module.Exit_status.WARNING)
    other_process = subprocess.Popen(
        ['sleep', '20'],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(process, ()).and_return(
        (process.stdout,),
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        other_process,
        (),
    ).and_return((other_process.stdout,))
    flexmock(other_process).should_call('kill').once()
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    assert (
        tuple(
            module.log_outputs(
                main_process=other_process,
                stream_processes=(process,),
                exclude_stdouts=(),
                output_log_level=logging.INFO,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )
        == ()
    )


def test_log_outputs_yields_sentinel_as_soon_as_all_stream_processes_exit():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('command_for_process').and_return('grep')

    process = subprocess.Popen(['true'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        ['true'],
        0,
        'borg',
        None,
    ).and_return(module.Exit_status.SUCCESS)
    other_process = subprocess.Popen(
        ['sleep', '20'],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(process, ()).and_return(
        (process.stdout,),
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        other_process,
        (),
    ).and_return((other_process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    for value in module.log_outputs(
        main_process=other_process,
        stream_processes=(process,),
        exclude_stdouts=(),
        output_log_level=logging.INFO,
        borg_local_path='borg',
        borg_exit_codes=None,
    ):
        assert value == module.ALL_STREAM_PROCESSES_EXITED
        break

    # Now that we have what we need, no need to wait for the sleep to finish.
    other_process.kill()


@pytest.mark.timeout(15)
def test_log_outputs_vents_stream_processes_when_main_process_exits():
    '''
    Execute a command to generate a longish random string and pipe it into another command that
    exits quickly. The test is basically to ensure we don't hang forever waiting for the exited
    process to read the pipe, and that the string-generating process eventually gets vented and
    exits.
    '''
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('command_for_process').and_return('grep')

    stream_process = subprocess.Popen(
        [
            sys.executable,
            '-c',
            "import random, string; print(''.join(random.choice(string.ascii_letters) for _ in range(1000000)))",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    main_process = subprocess.Popen(
        ['true'],
        stdin=stream_process.stdout,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        stream_process,
        (stream_process.stdout,),
    ).and_return((stream_process.stderr,))
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        main_process,
        (stream_process.stdout,),
    ).and_return((main_process.stdout,))
    flexmock(module.os).should_call('read').with_args(
        stream_process.stderr.fileno(), int
    ).at_least().once()
    flexmock(module.os).should_call('read').with_args(
        stream_process.stdout.fileno(), int
    ).at_least().once()
    flexmock(module.os).should_call('read').with_args(
        main_process.stdout.fileno(), int
    ).at_least().once()
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    values = tuple(
        module.log_outputs(
            main_process=main_process,
            stream_processes=(stream_process,),
            exclude_stdouts=(stream_process.stdout,),
            output_log_level=logging.INFO,
            borg_local_path='borg',
            borg_exit_codes=None,
        )
    )

    assert tuple(value for value in values if value is not module.ALL_STREAM_PROCESSES_EXITED) == ()


@pytest.mark.timeout(15)
def test_log_outputs_vents_stream_processes_when_main_process_closes_its_output_buffers_and_then_exits():
    '''
    Execute a command to generate a longish random string and pipe it into another command that
    closes its output buffers and then exits quickly. The test is basically to ensure we don't hang
    forever waiting for the exited process to read the pipe, and that the string-generating process
    eventually gets vented and exits.
    '''
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('command_for_process').and_return('grep')

    stream_process = subprocess.Popen(
        [
            sys.executable,
            '-c',
            "import random, string; print(''.join(random.choice(string.ascii_letters) for _ in range(1000000)))",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    main_process = subprocess.Popen(
        [sys.executable, '-c', 'import os, time; os.close(1); os.close(2); time.sleep(0.5)'],
        stdin=stream_process.stdout,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        stream_process,
        (stream_process.stdout,),
    ).and_return((stream_process.stderr,))
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        main_process,
        (stream_process.stdout,),
    ).and_return((main_process.stdout,))
    flexmock(module.os).should_call('read').with_args(
        stream_process.stderr.fileno(), int
    ).at_least().once()
    flexmock(module.os).should_call('read').with_args(
        stream_process.stdout.fileno(), int
    ).at_least().once()
    flexmock(module.os).should_call('read').with_args(
        main_process.stdout.fileno(), int
    ).at_least().once()
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    values = tuple(
        module.log_outputs(
            main_process=main_process,
            stream_processes=(stream_process,),
            exclude_stdouts=(stream_process.stdout,),
            output_log_level=logging.INFO,
            borg_local_path='borg',
            borg_exit_codes=None,
        )
    )

    assert tuple(value for value in values if value is not module.ALL_STREAM_PROCESSES_EXITED) == ()


@pytest.mark.timeout(15)
def test_log_outputs_does_not_double_vent_stream_process_when_it_closes_its_output_buffers():
    '''
    Ensure that a stream process is only vented at most once—that its output buffers aren't
    re-registered for venting multiple times.
    '''
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('command_for_process').and_return('grep')

    stream_process = subprocess.Popen(
        [sys.executable, '-c', 'import os, time; os.close(1); os.close(2); time.sleep(0.5)'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    main_process = subprocess.Popen(
        ['true'],
        stdin=stream_process.stdout,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        stream_process,
        (stream_process.stdout,),
    ).and_return((stream_process.stderr,))
    flexmock(module).should_call('read_lines').with_args(stream_process.stdout, object).once()
    flexmock(module).should_call('read_lines').with_args(stream_process.stderr, object).once()
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        main_process,
        (stream_process.stdout,),
    ).and_return((main_process.stdout,))
    flexmock(module).should_call('read_lines').with_args(main_process.stdout, object).once()
    flexmock(module.os).should_call('read').with_args(
        stream_process.stderr.fileno(), int
    ).at_least().once()
    flexmock(module.os).should_call('read').with_args(
        stream_process.stdout.fileno(), int
    ).at_least().once()
    flexmock(module.os).should_call('read').with_args(
        main_process.stdout.fileno(), int
    ).at_least().once()
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    values = tuple(
        module.log_outputs(
            main_process=main_process,
            stream_processes=(stream_process,),
            exclude_stdouts=(stream_process.stdout,),
            output_log_level=logging.INFO,
            borg_local_path='borg',
            borg_exit_codes=None,
        )
    )

    assert tuple(value for value in values if value is not module.ALL_STREAM_PROCESSES_EXITED) == ()


def test_log_outputs_does_not_error_when_one_process_exits():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('command_for_process').and_return('grep')

    process = subprocess.Popen(
        [
            sys.executable,
            '-c',
            "import random, string; print(''.join(random.choice(string.ascii_letters) for _ in range(40000)))",
        ],
        stdout=None,  # Specifically test the case of a process without stdout captured.
        stderr=None,
    )
    other_process = subprocess.Popen(
        ['true'],
        stdin=process.stdout,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        process,
        (process.stdout,),
    ).and_return((process.stderr,))
    flexmock(module).should_receive('output_buffers_for_process').with_args(
        other_process,
        (process.stdout,),
    ).and_return((other_process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    values = tuple(
        module.log_outputs(
            main_process=other_process,
            stream_processes=(process,),
            exclude_stdouts=(process.stdout,),
            output_log_level=logging.INFO,
            borg_local_path='borg',
            borg_exit_codes=None,
        )
    )

    assert len(tuple(value for value in values if value is module.ALL_STREAM_PROCESSES_EXITED)) == 1
    assert tuple(value for value in values if value is not module.ALL_STREAM_PROCESSES_EXITED) == ()


def test_log_outputs_truncates_long_error_output():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('command_for_process').and_return('grep')

    process = subprocess.Popen(['grep'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        ['grep'],
        2,
        'borg',
        None,
    ).and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('output_buffers_for_process').and_return((process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    with pytest.raises(subprocess.CalledProcessError) as error:
        tuple(
            flexmock(module, ERROR_OUTPUT_MAX_LINE_COUNT=0).log_outputs(
                main_process=process,
                stream_processes=(),
                exclude_stdouts=(),
                output_log_level=logging.INFO,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )

    assert error.value.returncode == 2
    assert error.value.output.startswith('...')


def test_log_outputs_with_no_output_logs_nothing():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log').never()
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.SUCCESS)

    process = subprocess.Popen(['true'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    flexmock(module).should_receive('output_buffers_for_process').and_return((process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    assert (
        tuple(
            module.log_outputs(
                main_process=process,
                stream_processes=(),
                exclude_stdouts=(),
                output_log_level=logging.INFO,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )
        == ()
    )


def test_log_outputs_with_unfinished_process_waits_for_it():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log').never()
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.SUCCESS)

    process = subprocess.Popen(['sleep', '0.001'], stdout=subprocess.PIPE)
    flexmock(process).should_call('poll').at_least().once()
    flexmock(module).should_receive('output_buffers_for_process').and_return((process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    assert (
        tuple(
            module.log_outputs(
                main_process=process,
                stream_processes=(),
                exclude_stdouts=(),
                output_log_level=logging.INFO,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )
        == ()
    )


def test_log_outputs_includes_error_output_when_output_spans_multiple_chunks():
    flexmock(module, BUFFER_POLL_TIMEOUT_MILLISECONDS=10)
    flexmock(module.logger).should_receive('log')
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('command_for_process').and_return(sys.executable)

    process = subprocess.Popen(
        [
            sys.executable,
            '-c',
            (
                'import os, sys; '
                f'os.write(sys.stdout.fileno(), b"x" * {module.READ_CHUNK_SIZE + 10}); '
                'os.write(sys.stdout.fileno(), b"\\nERROR: critical failure"); '
                'os.close(1); '
                'os._exit(2)'
            ),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    flexmock(module).should_receive('output_buffers_for_process').and_return((process.stdout,))
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    with pytest.raises(subprocess.CalledProcessError) as error:
        tuple(
            module.log_outputs(
                main_process=process,
                stream_processes=(),
                exclude_stdouts=(),
                output_log_level=logging.ERROR,
                borg_local_path='borg',
                borg_exit_codes=None,
            )
        )

    assert error.value.output
    assert 'ERROR: critical failure' in error.value.output


def test_generator_reader_as_context_manager_closes_on_exit():
    generator = (chunk for chunk in (b'abc', b'def', b'geh'))

    with module.Generator_reader(generator) as reader:
        pass

    assert not reader.buffer
    assert not reader.buffer_size
    assert tuple(generator) == ()
