import subprocess

import pytest
from flexmock import flexmock

from borgmatic import execute as module


@pytest.mark.parametrize(
    'command,borg_local_path,expected_result',
    (
        (['foo', 'bar'], 'borg', False),
        (['borg', 'list'], 'borg', True),
        (['borg1', 'list'], 'borg', False),
        (['borg', 'list'], 'borg1', False),
        ([], 'borg', False),
        ('foo bar', 'borg', False),
        ('borg list', 'borg', True),
        ('', 'borg', False),
    ),
)
def test_command_is_borg_matches_local_path_to_command(command, borg_local_path, expected_result):
    assert module.command_is_borg(command, borg_local_path) == expected_result


@pytest.mark.parametrize(
    'command_is_borg,exit_code,borg_exit_codes,expected_result',
    (
        (False, 2, None, module.Exit_status.ERROR),
        (True, 2, None, module.Exit_status.ERROR),
        (False, 1, None, module.Exit_status.ERROR),
        (True, 1, None, module.Exit_status.WARNING),
        (False, 100, None, module.Exit_status.ERROR),
        (True, 100, None, module.Exit_status.WARNING),
        (False, 0, None, module.Exit_status.SUCCESS),
        (True, 0, None, module.Exit_status.SUCCESS),
        # -9 exit code occurs when child process get SIGKILLed.
        (False, -9, None, module.Exit_status.ERROR),
        (True, -9, None, module.Exit_status.ERROR),
        (True, None, None, module.Exit_status.STILL_RUNNING),
        (True, 1, [], module.Exit_status.WARNING),
        (True, 1, [{'code': 1}], module.Exit_status.WARNING),
        (False, 1, [{'code': 100, 'treat_as': 'error'}], module.Exit_status.ERROR),
        (True, 1, [{'code': 100, 'treat_as': 'error'}], module.Exit_status.WARNING),
        (True, 1, [{'code': 1, 'treat_as': 'error'}], module.Exit_status.ERROR),
        (True, 2, [{'code': 99, 'treat_as': 'warning'}], module.Exit_status.ERROR),
        (True, 2, [{'code': 2, 'treat_as': 'warning'}], module.Exit_status.WARNING),
        (True, 100, [{'code': 1, 'treat_as': 'error'}], module.Exit_status.WARNING),
        (True, 100, [], module.Exit_status.WARNING),
        (True, 100, [{'code': 100, 'treat_as': 'error'}], module.Exit_status.ERROR),
        (True, 101, [], module.Exit_status.ERROR),
        (True, 101, [{'code': 101, 'treat_as': 'warning'}], module.Exit_status.WARNING),
        (True, 102, [], module.Exit_status.ERROR),
        (True, 102, [{'code': 102, 'treat_as': 'warning'}], module.Exit_status.WARNING),
        (True, 103, [], module.Exit_status.WARNING),
        (True, 103, [{'code': 103, 'treat_as': 'error'}], module.Exit_status.ERROR),
        (True, 104, [], module.Exit_status.ERROR),
        (True, 104, [{'code': 104, 'treat_as': 'warning'}], module.Exit_status.WARNING),
        (True, 105, [], module.Exit_status.ERROR),
        (True, 105, [{'code': 105, 'treat_as': 'warning'}], module.Exit_status.WARNING),
        (True, 106, [], module.Exit_status.ERROR),
        (True, 106, [{'code': 106, 'treat_as': 'warning'}], module.Exit_status.WARNING),
        (True, 107, [], module.Exit_status.WARNING),
        (True, 107, [{'code': 107, 'treat_as': 'error'}], module.Exit_status.ERROR),
    ),
)
def test_interpret_exit_code_respects_exit_code_and_borg_local_path(
    command_is_borg,
    exit_code,
    borg_exit_codes,
    expected_result,
):
    flexmock(module).should_receive('command_is_borg').and_return(command_is_borg)

    assert (
        module.interpret_exit_code(
            command=flexmock(),
            exit_code=exit_code,
            borg_local_path=flexmock(),
            borg_exit_codes=borg_exit_codes,
        )
        is expected_result
    )


def test_command_for_process_converts_sequence_command_to_string():
    process = flexmock(args=['foo', 'bar', 'baz'])

    assert module.command_for_process(process) == 'foo bar baz'


def test_command_for_process_passes_through_string_command():
    process = flexmock(args='foo bar baz')

    assert module.command_for_process(process) == 'foo bar baz'


def test_output_buffers_for_process_returns_stdout_and_stderr_by_default():
    stdout = flexmock()
    stderr = flexmock()
    process = flexmock(stdout=stdout, stderr=stderr)

    assert module.output_buffers_for_process(process, exclude_stdouts=[flexmock(), flexmock()]) == (
        stdout,
        stderr,
    )


def test_output_buffers_for_process_returns_stderr_only_when_stdout_excluded():
    stdout = flexmock()
    stderr = flexmock()
    process = flexmock(stdout=stdout, stderr=stderr)

    assert module.output_buffers_for_process(process, exclude_stdouts=[flexmock(), stdout]) == (
        stderr,
    )


def test_borg_json_log_line_to_record_parses_log_message_line():
    line = '{"type": "log_message", "levelname": "INFO", "time": 12345, "message": "All done", "name": "borg.something"}'

    record = module.borg_json_log_line_to_record(line, module.logging.INFO)

    assert record.levelno == module.logging.INFO
    assert record.created == 12345
    assert record.msg == 'All done'
    assert record.msgid is None
    assert record.levelname == 'INFO'
    assert record.name == 'borg.something'


def test_borg_json_log_line_to_record_parses_log_message_line_with_message_id():
    line = '{"type": "log_message", "levelname": "INFO", "time": 12345, "message": "All done", "msgid": "all.done", "name": "borg.something"}'

    record = module.borg_json_log_line_to_record(line, module.logging.INFO)

    assert record.levelno == module.logging.INFO
    assert record.created == 12345
    assert record.msg == 'All done'
    assert record.msgid == 'all.done'
    assert record.levelname == 'INFO'
    assert record.name == 'borg.something'


def test_borg_json_log_line_to_record_elevates_log_message_info_level_to_small_jump_in_log_level():
    line = '{"type": "log_message", "levelname": "INFO", "time": 12345, "message": "All done", "name": "borg.something"}'

    record = module.borg_json_log_line_to_record(line, 25)

    assert record.levelno == 25
    assert record.created == 12345
    assert record.msg == 'All done'
    assert record.msgid is None
    assert record.levelname in {'ANSWER', 'Level 25'}
    assert record.name == 'borg.something'


def test_borg_json_log_line_to_record_elevates_log_message_and_includes_message_id():
    line = '{"type": "log_message", "levelname": "INFO", "time": 12345, "message": "All done", "msgid": "all.done", "name": "borg.something"}'

    record = module.borg_json_log_line_to_record(line, 25)

    assert record.levelno == 25
    assert record.created == 12345
    assert record.msg == 'All done'
    assert record.msgid == 'all.done'
    assert record.levelname in {'ANSWER', 'Level 25'}
    assert record.name == 'borg.something'


def test_borg_json_log_line_to_record_does_not_elevate_log_message_info_level_to_big_jump_in_log_level():
    line = '{"type": "log_message", "levelname": "INFO", "time": 12345, "message": "All done", "name": "borg.something"}'

    record = module.borg_json_log_line_to_record(line, 40)

    assert record.levelno == module.logging.INFO
    assert record.created == 12345
    assert record.msg == 'All done'
    assert record.msgid is None
    assert record.levelname == 'INFO'
    assert record.name == 'borg.something'


def test_borg_json_log_line_with_none_log_level_parses_log_message_line():
    line = '{"type": "log_message", "levelname": "INFO", "time": 12345, "message": "All done", "name": "borg.something"}'

    record = module.borg_json_log_line_to_record(line, None)

    assert record.levelno == module.logging.INFO
    assert record.created == 12345
    assert record.msg == 'All done'
    assert record.msgid is None
    assert record.levelname == 'INFO'
    assert record.name == 'borg.something'


def test_borg_json_log_line_to_record_parses_file_status_line():
    flexmock(module.time).should_receive('time').and_return(12345)
    line = '{"type": "file_status", "status": "-", "path": "/foo/bar"}'

    record = module.borg_json_log_line_to_record(line, module.logging.INFO)

    assert record.levelno == module.logging.INFO
    assert record.created == 12345
    assert record.msg == '- /foo/bar'
    assert record.msgid is None
    assert record.levelname == 'INFO'
    assert record.name == 'borg.file_status'


def test_borg_json_log_line_to_record_parses_file_status_line_with_message_id():
    flexmock(module.time).should_receive('time').and_return(12345)
    line = '{"type": "file_status", "status": "-", "path": "/foo/bar", "msgid": "hi.there"}'

    record = module.borg_json_log_line_to_record(line, module.logging.INFO)

    assert record.levelno == module.logging.INFO
    assert record.created == 12345
    assert record.msg == '- /foo/bar'
    assert record.msgid == 'hi.there'
    assert record.levelname == 'INFO'
    assert record.name == 'borg.file_status'


def test_borg_json_log_line_to_record_handles_invalid_json():
    line = '{invalid'

    assert module.borg_json_log_line_to_record(line, module.logging.INFO) is None


def test_borg_json_log_line_to_record_handles_non_dict_json():
    line = '[]'

    assert module.borg_json_log_line_to_record(line, module.logging.INFO) is None


def test_borg_json_log_line_to_record_handles_json_dict_without_type():
    line = '{"status": "-", "path": "/foo/bar"}'

    assert module.borg_json_log_line_to_record(line, module.logging.INFO) is None


def test_log_line_to_record_makes_log_record():
    line = 'All done'

    record = module.log_line_to_record(line, module.logging.INFO)

    assert record.msg == line
    assert record.levelno == module.logging.INFO
    assert record.levelname == 'INFO'


def test_parse_log_line_with_borg_command_parses_borg_log_line():
    record = flexmock()
    flexmock(module).should_receive('borg_json_log_line_to_record').and_return(record).once()
    flexmock(module).should_receive('log_line_to_record').never()

    assert (
        module.parse_log_line(
            'All done',
            module.logging.INFO,
            elevate_stderr=False,
            borg_local_path='borg',
            command=['borg', 'do-stuff'],
        )
        == record
    )


def test_parse_log_line_with_borg_command_parses_borg_log_line_with_string_command():
    record = flexmock()
    flexmock(module).should_receive('borg_json_log_line_to_record').and_return(record).once()
    flexmock(module).should_receive('log_line_to_record').never()

    assert (
        module.parse_log_line(
            'All done',
            module.logging.INFO,
            elevate_stderr=False,
            borg_local_path='borg',
            command='borg do-stuff',
        )
        == record
    )


def test_parse_log_line_without_borg_command_parses_plain_log_line():
    record = flexmock()
    flexmock(module).should_receive('borg_json_log_line_to_record').never()
    flexmock(module).should_receive('log_line_to_record').and_return(record).once()

    assert (
        module.parse_log_line(
            'All done',
            module.logging.INFO,
            elevate_stderr=False,
            borg_local_path='borg',
            command=['totally-not-borg', 'do-stuff'],
        )
        == record
    )


def test_parse_log_line_without_borg_command_parses_plain_log_line_with_string_command():
    record = flexmock()
    flexmock(module).should_receive('borg_json_log_line_to_record').never()
    flexmock(module).should_receive('log_line_to_record').and_return(record).once()

    assert (
        module.parse_log_line(
            'All done',
            module.logging.INFO,
            elevate_stderr=False,
            borg_local_path='borg',
            command='totally-not-borg do-stuff',
        )
        == record
    )


def test_parse_log_line_with_elevate_stderr_makes_error_record():
    record = flexmock()
    flexmock(module).should_receive('borg_json_log_line_to_record').never()
    flexmock(module).should_receive('log_line_to_record').with_args(
        'All done', module.logging.ERROR
    ).and_return(record).once()

    assert (
        module.parse_log_line(
            'All done',
            module.logging.INFO,
            elevate_stderr=True,
            borg_local_path='borg',
            command=['totally-not-borg', 'do-stuff'],
        )
        == record
    )


def test_parse_log_line_with_elevate_stderr_and_warning_prefix_makes_warning_record():
    record = flexmock()
    flexmock(module).should_receive('borg_json_log_line_to_record').never()
    flexmock(module).should_receive('log_line_to_record').with_args(
        'warning: All done', module.logging.WARNING
    ).and_return(record).once()

    assert (
        module.parse_log_line(
            'warning: All done',
            module.logging.INFO,
            elevate_stderr=True,
            borg_local_path='borg',
            command=['totally-not-borg', 'do-stuff'],
        )
        == record
    )


def test_handle_log_record_with_info_under_max_line_count_ignores_it():
    last_lines = ['last']
    flexmock(module.logger).should_receive('handle').once()
    log_record = flexmock(levelno=module.logging.INFO, getMessage=lambda: 'line')

    assert (
        module.handle_log_record(
            log_record,
            last_lines,
        )
        == log_record
    )

    assert last_lines == ['last']


def test_handle_log_record_with_warning_under_max_line_count_appends():
    last_lines = ['last']
    flexmock(module.logger).should_receive('handle').once()
    log_record = flexmock(levelno=module.logging.WARNING, getMessage=lambda: 'line')

    assert (
        module.handle_log_record(
            log_record,
            last_lines,
        )
        == log_record
    )

    assert last_lines == ['last', 'line']


def test_handle_log_record_with_error_under_max_line_count_appends():
    last_lines = ['last']
    flexmock(module.logger).should_receive('handle').once()
    log_record = flexmock(levelno=module.logging.ERROR, getMessage=lambda: 'line')

    assert (
        module.handle_log_record(
            log_record,
            last_lines,
        )
        == log_record
    )

    assert last_lines == ['last', 'line']


def test_handle_log_record_with_info_over_max_line_count_ignores_it():
    original_last_lines = [str(number) for number in range(module.ERROR_OUTPUT_MAX_LINE_COUNT)]
    last_lines = list(original_last_lines)
    flexmock(module.logger).should_receive('handle').once()
    log_record = flexmock(levelno=module.logging.INFO, getMessage=lambda: 'line')

    assert (
        module.handle_log_record(
            log_record,
            last_lines,
        )
        == log_record
    )

    assert last_lines == original_last_lines


def test_handle_log_record_with_warning_over_max_line_count_trims_and_appends():
    original_last_lines = [str(number) for number in range(module.ERROR_OUTPUT_MAX_LINE_COUNT)]
    last_lines = list(original_last_lines)
    flexmock(module.logger).should_receive('handle').once()
    log_record = flexmock(levelno=module.logging.WARNING, getMessage=lambda: 'line')

    assert (
        module.handle_log_record(
            log_record,
            last_lines,
        )
        == log_record
    )

    assert last_lines == [*original_last_lines[1:], 'line']


def test_handle_log_record_with_error_over_max_line_count_trims_and_appends():
    original_last_lines = [str(number) for number in range(module.ERROR_OUTPUT_MAX_LINE_COUNT)]
    last_lines = list(original_last_lines)
    flexmock(module.logger).should_receive('handle').once()
    log_record = flexmock(levelno=module.logging.ERROR, getMessage=lambda: 'line')

    assert (
        module.handle_log_record(
            log_record,
            last_lines,
        )
        == log_record
    )

    assert last_lines == [*original_last_lines[1:], 'line']


def test_handle_log_record_without_last_lines_just_handles():
    flexmock(module.logger).should_receive('handle').once()
    log_record = flexmock(levelno=module.logging.INFO, getMessage=lambda: 'line')

    assert module.handle_log_record(log_record) == log_record


def test_log_buffer_lines_without_buffer_readers_bails():
    flexmock(module.select).should_receive('poll').never()

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers={},
                process_metadatas={},
                output_log_level=flexmock(),
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_buffer_lines_without_ready_buffers_bails():
    buffer_readers = {flexmock(fileno=lambda: 5): flexmock()}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(()).once()

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas={},
                output_log_level=flexmock(),
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_buffer_lines_with_ready_buffer_and_running_process_handles_each_log_line():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(
            lines=iter((('hi', 'there'),)), process=process
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').and_return(flexmock())
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).twice()

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas=process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_buffer_lines_with_ready_buffer_and_running_process_and_raw_byte_reader_skips_logging():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(
            lines=iter(((b'hi', b'there'),)),
            process=process,
            raw=True,
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').never()
    flexmock(module).should_receive('handle_log_record').never()

    assert tuple(
        module.log_buffer_lines(
            buffer_readers=buffer_readers,
            process_metadatas=process_metadatas,
            output_log_level=module.logging.INFO,
            borg_local_path=flexmock(),
        )
    ) == (b'hi', b'there')


def test_log_buffer_lines_with_ready_buffer_and_capture_process_yields_each_line():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(
            lines=iter((('hi', 'there'),)), process=process
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=True)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').and_return(flexmock())
    flexmock(module).should_receive('handle_log_record').and_return(
        flexmock(levelno=None, getMessage=lambda: 'message')
    ).twice()

    assert tuple(
        module.log_buffer_lines(
            buffer_readers=buffer_readers,
            process_metadatas=process_metadatas,
            output_log_level=flexmock(),
            borg_local_path=flexmock(),
        )
    ) == ('message', 'message')


def test_log_buffer_lines_with_ready_buffer_and_same_log_level_and_capture_process_yields_each_line():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(
            lines=iter((('hi', 'there'),)), process=process
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=True)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').and_return(flexmock())
    flexmock(module).should_receive('handle_log_record').and_return(
        flexmock(levelno=module.logging.INFO, getMessage=lambda: 'message')
    ).twice()

    assert tuple(
        module.log_buffer_lines(
            buffer_readers=buffer_readers,
            process_metadatas=process_metadatas,
            output_log_level=module.logging.INFO,
            borg_local_path=flexmock(),
        )
    ) == ('message', 'message')


def test_log_buffer_lines_with_ready_buffer_and_higher_log_level_and_capture_process_does_not_yield_each_line():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(
            lines=iter((('hi', 'there'),)), process=process
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=True)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').and_return(flexmock())
    flexmock(module).should_receive('handle_log_record').and_return(
        flexmock(levelno=module.logging.DEBUG, getMessage=lambda: 'message')
    ).twice()

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas=process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_buffer_lines_with_ready_buffer_and_log_level_equal_to_output_log_level_and_capture_process_yields_each_line():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(
            lines=iter((('hi', 'there'),)), process=process
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=True)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').and_return(flexmock())
    flexmock(module).should_receive('handle_log_record').and_return(
        flexmock(levelno=module.logging.INFO, getMessage=lambda: 'message')
    ).twice()

    assert tuple(
        module.log_buffer_lines(
            buffer_readers=buffer_readers,
            process_metadatas=process_metadatas,
            output_log_level=module.logging.INFO,
            borg_local_path=flexmock(),
        )
    ) == ('message', 'message')


def test_log_buffer_lines_with_ready_eof_buffer_and_running_process_removes_it():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(lines=iter(()), process=process)
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').never()
    flexmock(module).should_receive('handle_log_record').never()

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas=process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )
    assert buffer_readers == {}


def test_log_buffer_lines_with_ready_buffer_with_empty_line_skips_it():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(lines=iter((('',),)), process=process)
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').never()
    flexmock(module).should_receive('handle_log_record').never()

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas=process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_buffer_lines_with_multiple_ready_buffers_and_running_processes_handles_log_lines_from_each():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    other_process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(
            lines=iter((('hi', 'there'),)), process=process
        ),
        flexmock(fileno=lambda: 6): module.Buffer_reader(
            lines=iter((('foo', 'bar'),)), process=other_process
        ),
    }
    process_metadatas = {
        process: module.Process_metadata(last_lines=[], capture=False),
        other_process: module.Process_metadata(last_lines=[], capture=False),
    }
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('register').with_args(6, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(
        ((5, module.select.POLLIN), (6, module.select.POLLIN))
    ).once()
    flexmock(module).should_receive('parse_log_line').and_return(flexmock())
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).times(4)

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas=process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_buffer_lines_with_multiple_ready_buffers_from_same_running_process_handles_all_log_lines():
    process = flexmock(poll=lambda: None, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(fileno=lambda: 5): module.Buffer_reader(
            lines=iter((('hi', 'there'),)), process=process
        ),
        flexmock(fileno=lambda: 6): module.Buffer_reader(
            lines=iter((('foo', 'bar'),)), process=process
        ),
    }
    process_metadatas = {
        process: module.Process_metadata(last_lines=[], capture=False),
    }
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('register').with_args(6, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(
        ((5, module.select.POLLIN), (6, module.select.POLLIN))
    ).once()
    flexmock(module).should_receive('parse_log_line').and_return(flexmock())
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).times(4)

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas=process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_buffer_lines_with_ready_stderr_buffer_and_running_process_elevates_stderr():
    process_stderr = flexmock(fileno=lambda: 5)
    process = flexmock(poll=lambda: None, stderr=process_stderr, args=flexmock())
    buffer_readers = {
        process_stderr: module.Buffer_reader(lines=iter((('hi', 'there'),)), process=process)
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=True, borg_local_path=object, command=object
    ).and_return(flexmock()).twice()
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).twice()

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas=process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_buffer_lines_with_ready_stdout_buffer_and_running_process_does_not_elevate_stderr():
    process_stdout = flexmock(fileno=lambda: 5)
    process = flexmock(poll=lambda: None, stdout=process_stdout, stderr=flexmock(), args=flexmock())
    buffer_readers = {
        process_stdout: module.Buffer_reader(lines=iter((('hi', 'there'),)), process=process)
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).twice()
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).twice()

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas=process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_buffer_lines_with_ready_stderr_buffer_and_capture_stderr_does_not_elevate_stderr():
    process_stderr = flexmock(fileno=lambda: 5)
    process = flexmock(poll=lambda: None, stderr=process_stderr, args=flexmock())
    buffer_readers = {
        process_stderr: module.Buffer_reader(lines=iter((('hi', 'there'),)), process=process)
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    poll = flexmock()
    flexmock(module.select).should_receive('poll').and_return(poll)
    poll.should_receive('register').with_args(5, module.select.POLLIN).once()
    poll.should_receive('poll').and_return(((5, module.select.POLLIN),)).once()
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).twice()
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).twice()

    assert (
        tuple(
            module.log_buffer_lines(
                buffer_readers=buffer_readers,
                process_metadatas=process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
                capture_stderr=True,
            )
        )
        == ()
    )


def test_raise_for_process_errors_with_no_processes_bails():
    process = flexmock()
    process.should_receive('poll').never()
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}

    assert (
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas={},
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        is None
    )


def test_raise_for_process_errors_with_running_process_bails():
    process = flexmock(poll=lambda: None)
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}

    assert (
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        is None
    )


def test_raise_for_process_errors_with_running_process_and_no_buffer_readers_waits_and_bails():
    process = flexmock()
    process.should_receive('poll').never()
    process.should_receive('wait').and_return(None).once()
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}

    assert (
        module.raise_for_process_errors(
            buffer_readers={},
            process_metadatas=process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        is None
    )


def test_raise_for_process_errors_with_successful_process_bails():
    process = flexmock(poll=lambda: 0, args=flexmock())
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.SUCCESS)

    assert (
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        is None
    )


def test_raise_for_process_errors_with_warning_process_returns_warning_status():
    process = flexmock(poll=lambda: 1, args=flexmock())
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.WARNING)

    assert (
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        == module.Exit_status.WARNING
    )


def test_raise_for_process_errors_with_error_process_raises():
    process = flexmock(poll=lambda: 3, args=flexmock())
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {
        process: module.Process_metadata(last_lines=['hi', 'there'], capture=False)
    }
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('log_remaining_buffer_lines').and_return(())
    command = flexmock()
    flexmock(module).should_receive('command_for_process').and_return(command)

    with pytest.raises(module.subprocess.CalledProcessError) as error:
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )

    assert error.value.returncode == 3
    assert error.value.cmd == command
    assert error.value.output == 'hi\nthere'


def test_raise_for_process_errors_with_success_process_and_warning_process_returns_warning_status():
    process = flexmock(poll=lambda: 0, args=flexmock())
    other_process = flexmock(poll=lambda: 1, args=flexmock())
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {
        process: module.Process_metadata(last_lines=['hi', 'there'], capture=False),
        other_process: module.Process_metadata(last_lines=['and', 'stuff'], capture=False),
    }
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 0, object, object
    ).and_return(module.Exit_status.SUCCESS)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 1, object, object
    ).and_return(module.Exit_status.WARNING)
    flexmock(module).should_receive('log_remaining_buffer_lines').and_return(())
    flexmock(module).should_receive('command_for_process').never()

    assert (
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        == module.Exit_status.WARNING
    )


def test_raise_for_process_errors_with_success_process_and_previously_killed_warning_process_bails():
    process = flexmock(poll=lambda: 0, args=flexmock())
    other_process = flexmock(poll=lambda: 1, args=flexmock())
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {
        process: module.Process_metadata(last_lines=['hi', 'there'], capture=False),
        other_process: module.Process_metadata(
            last_lines=['and', 'stuff'], capture=False, killed=True
        ),
    }
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 0, object, object
    ).and_return(module.Exit_status.SUCCESS)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 1, object, object
    ).never()
    flexmock(module).should_receive('log_remaining_buffer_lines').and_return(())
    flexmock(module).should_receive('command_for_process').never()

    assert (
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        is None
    )


def test_raise_for_process_errors_with_warning_process_and_error_process_raises():
    process = flexmock(poll=lambda: 1, args=flexmock())
    other_process = flexmock(poll=lambda: 3, args=flexmock())
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {
        process: module.Process_metadata(last_lines=['hi', 'there'], capture=False),
        other_process: module.Process_metadata(last_lines=['and', 'stuff'], capture=False),
    }
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 1, object, object
    ).and_return(module.Exit_status.WARNING)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 3, object, object
    ).and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('log_remaining_buffer_lines').and_return(())
    command = flexmock()
    flexmock(module).should_receive('command_for_process').and_return(command)

    with pytest.raises(module.subprocess.CalledProcessError) as error:
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )

    assert error.value.returncode == 3
    assert error.value.cmd == command
    assert error.value.output == 'and\nstuff'


def test_raise_for_process_errors_with_warning_process_and_running_process_kills_and_returns_warning_status():
    process = flexmock(poll=lambda: 1, args=flexmock())
    other_process = flexmock(
        poll=lambda: None, stdout=flexmock(read=lambda size: None), args=flexmock(), pid=999
    )
    flexmock(module.psutil).should_receive('Process').with_args(999).and_return(
        flexmock(children=lambda recursive: [flexmock(kill=lambda: None)])
    )
    other_process.should_receive('kill').once()
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {
        process: module.Process_metadata(last_lines=['hi', 'there'], capture=False),
        other_process: module.Process_metadata(last_lines=['and', 'stuff'], capture=False),
    }
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 1, object, object
    ).and_return(module.Exit_status.WARNING)
    flexmock(module).should_receive('log_remaining_buffer_lines').and_return(())
    command = flexmock()
    flexmock(module).should_receive('command_for_process').and_return(command)

    assert (
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        == module.Exit_status.WARNING
    )


def test_raise_for_process_errors_twice_with_warning_process_and_running_process_kills_only_once():
    process = flexmock(poll=lambda: 1, args=flexmock())
    other_process = flexmock(
        poll=lambda: None, stdout=flexmock(read=lambda size: None), args=flexmock(), pid=999
    )
    flexmock(module.psutil).should_receive('Process').with_args(999).and_return(
        flexmock(children=lambda recursive: [flexmock(kill=lambda: None)])
    )
    other_process.should_receive('kill').once()
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {
        process: module.Process_metadata(last_lines=['hi', 'there'], capture=False),
        other_process: module.Process_metadata(last_lines=['and', 'stuff'], capture=False),
    }
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 1, object, object
    ).and_return(module.Exit_status.WARNING)
    flexmock(module).should_receive('log_remaining_buffer_lines').and_return(())
    command = flexmock()
    flexmock(module).should_receive('command_for_process').and_return(command)

    assert (
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        == module.Exit_status.WARNING
    )

    assert process_metadatas[other_process].killed is True
    other_process.should_receive('poll').and_return(-9)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, -9, object, object
    ).and_return(module.Exit_status.ERROR)

    assert (
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )
        == module.Exit_status.WARNING
    )


def test_raise_for_process_errors_with_error_process_and_running_process_kills_and_raises():
    process = flexmock(poll=lambda: 3, args=flexmock())
    other_process = flexmock(
        poll=lambda: None, stdout=flexmock(read=lambda size: None), args=flexmock(), pid=999
    )
    flexmock(module.psutil).should_receive('Process').with_args(999).and_return(
        flexmock(children=lambda recursive: [flexmock(kill=lambda: None)])
    )
    other_process.should_receive('kill').once()
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {
        process: module.Process_metadata(last_lines=['hi', 'there'], capture=False),
        other_process: module.Process_metadata(last_lines=['and', 'stuff'], capture=False),
    }
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 3, object, object
    ).and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('log_remaining_buffer_lines').and_return(())
    command = flexmock()
    flexmock(module).should_receive('command_for_process').and_return(command)

    with pytest.raises(module.subprocess.CalledProcessError) as error:
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )

    assert error.value.returncode == 3
    assert error.value.cmd == command
    assert error.value.output == 'hi\nthere'


def test_raise_for_process_errors_twice_with_error_process_and_running_process_kills_only_once():
    process = flexmock(poll=lambda: 3, args=flexmock())
    other_process = flexmock(
        poll=lambda: None, stdout=flexmock(read=lambda size: None), args=flexmock(), pid=999
    )
    flexmock(module.psutil).should_receive('Process').with_args(999).and_return(
        flexmock(children=lambda recursive: [flexmock(kill=lambda: None)])
    )
    other_process.should_receive('kill').once()
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {
        other_process: module.Process_metadata(last_lines=['and', 'stuff'], capture=False),
        process: module.Process_metadata(last_lines=['hi', 'there'], capture=False),
    }
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, 3, object, object
    ).and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('log_remaining_buffer_lines').and_return(())
    command = flexmock()
    flexmock(module).should_receive('command_for_process').and_return(command)

    with pytest.raises(module.subprocess.CalledProcessError):
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )

    assert process_metadatas[other_process].killed is True
    other_process.should_receive('poll').and_return(-9)
    flexmock(module).should_receive('interpret_exit_code').with_args(
        object, -9, object, object
    ).and_return(module.Exit_status.ERROR)

    with pytest.raises(module.subprocess.CalledProcessError) as error:
        module.raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )

    assert error.value.returncode == 3
    assert error.value.cmd == command
    assert error.value.output == 'hi\nthere'


def test_raise_for_process_errors_with_warning_process_and_long_output_raises_with_truncated_output():
    process = flexmock(poll=lambda: 3, args=flexmock())
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=process)}
    process_metadatas = {
        process: module.Process_metadata(last_lines=['hi', 'there'], capture=False)
    }
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.ERROR)
    flexmock(module).should_receive('log_remaining_buffer_lines').and_return(())
    command = flexmock()
    flexmock(module).should_receive('command_for_process').and_return(command)

    with pytest.raises(module.subprocess.CalledProcessError) as error:
        flexmock(module, ERROR_OUTPUT_MAX_LINE_COUNT=2).raise_for_process_errors(
            buffer_readers,
            process_metadatas,
            output_log_level=None,
            borg_local_path=flexmock(),
            borg_exit_codes=flexmock(),
        )

    assert error.value.returncode == 3
    assert error.value.cmd == command
    assert error.value.output == '...\nhi\nthere'


def test_log_remaining_buffer_lines_without_buffer_readers_bails():
    process_metadatas = {flexmock(): module.Process_metadata(last_lines=[], capture=False)}
    flexmock(module).should_receive('parse_log_line').never()

    assert (
        tuple(
            module.log_remaining_buffer_lines(
                buffer_readers={},
                process_metadatas=process_metadatas,
                output_log_level=flexmock(),
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_remaining_buffer_lines_without_reader_process_bails():
    buffer_readers = {flexmock(): module.Buffer_reader(lines=flexmock(), process=None)}
    process_metadatas = {flexmock(): module.Process_metadata(last_lines=[], capture=False)}
    flexmock(module).should_receive('parse_log_line').never()

    assert (
        tuple(
            module.log_remaining_buffer_lines(
                buffer_readers,
                process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_remaining_buffer_lines_logs_each_line():
    process = flexmock(stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(): module.Buffer_reader(
            lines=(('hi', 'there'), ('and', 'stuff')),
            process=process,
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).times(4)
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).times(4)

    assert (
        tuple(
            module.log_remaining_buffer_lines(
                buffer_readers,
                process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_remaining_buffer_lines_with_raw_bytes_reader_skips_logging():
    process = flexmock(stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(): module.Buffer_reader(
            lines=((b'hi', b'there'), (b'and', b'stuff')),
            process=process,
            raw=True,
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    flexmock(module).should_receive('parse_log_line').never()
    flexmock(module).should_receive('handle_log_record').never()

    assert tuple(
        module.log_remaining_buffer_lines(
            buffer_readers,
            process_metadatas,
            output_log_level=module.logging.INFO,
            borg_local_path=flexmock(),
        )
    ) == (b'hi', b'there', b'and', b'stuff')


def test_log_remaining_buffer_lines_with_multiple_buffers_logs_lines_from_each():
    process = flexmock(stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(): module.Buffer_reader(
            lines=(('hi', 'there'),),
            process=process,
        ),
        flexmock(): module.Buffer_reader(
            lines=(('and', 'stuff'),),
            process=process,
        ),
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).times(4)
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).times(4)

    assert (
        tuple(
            module.log_remaining_buffer_lines(
                buffer_readers,
                process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_remaining_buffer_lines_with_stderr_buffer_elevates_stderr():
    stderr = flexmock()
    process = flexmock(stderr=stderr, args=flexmock())
    buffer_readers = {
        stderr: module.Buffer_reader(
            lines=(('hi', 'there'),),
            process=process,
        ),
        flexmock(): module.Buffer_reader(
            lines=(('and', 'stuff'),),
            process=process,
        ),
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=True, borg_local_path=object, command=object
    ).and_return(flexmock()).twice()
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).twice()
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).times(4)

    assert (
        tuple(
            module.log_remaining_buffer_lines(
                buffer_readers,
                process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_remaining_buffer_lines_with_stderr_buffer_and_capture_stderr_does_not_elevate_stderr():
    stderr = flexmock()
    process = flexmock(stderr=stderr, args=flexmock())
    buffer_readers = {
        stderr: module.Buffer_reader(
            lines=(('hi', 'there'),),
            process=process,
        ),
        flexmock(): module.Buffer_reader(
            lines=(('and', 'stuff'),),
            process=process,
        ),
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=False)}
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).times(4)
    flexmock(module).should_receive('handle_log_record').and_return(flexmock(levelno=10)).times(4)

    assert (
        tuple(
            module.log_remaining_buffer_lines(
                buffer_readers,
                process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
                capture_stderr=True,
            )
        )
        == ()
    )


def test_log_remaining_buffer_lines_with_capture_process_yields_each_line():
    process = flexmock(stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(): module.Buffer_reader(
            lines=(('hi', 'there'),),
            process=process,
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=True)}
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).twice()
    flexmock(module).should_receive('handle_log_record').and_return(
        flexmock(levelno=None, getMessage=lambda: 'message')
    ).twice()

    assert tuple(
        module.log_remaining_buffer_lines(
            buffer_readers,
            process_metadatas,
            output_log_level=module.logging.INFO,
            borg_local_path=flexmock(),
        )
    ) == ('message', 'message')


def test_log_remaining_buffer_lines_with_same_log_level_and_capture_process_yields_each_line():
    process = flexmock(stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(): module.Buffer_reader(
            lines=(('hi', 'there'),),
            process=process,
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=True)}
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).twice()
    flexmock(module).should_receive('handle_log_record').and_return(
        flexmock(levelno=module.logging.INFO, getMessage=lambda: 'message')
    ).twice()

    assert tuple(
        module.log_remaining_buffer_lines(
            buffer_readers,
            process_metadatas,
            output_log_level=module.logging.INFO,
            borg_local_path=flexmock(),
        )
    ) == ('message', 'message')


def test_log_remaining_buffer_lines_with_higher_log_level_and_capture_process_does_not_yield_each_line():
    process = flexmock(stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(): module.Buffer_reader(
            lines=(('hi', 'there'),),
            process=process,
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=True)}
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).twice()
    flexmock(module).should_receive('handle_log_record').and_return(
        flexmock(levelno=module.logging.DEBUG, getMessage=lambda: 'message')
    ).twice()

    assert (
        tuple(
            module.log_remaining_buffer_lines(
                buffer_readers,
                process_metadatas,
                output_log_level=module.logging.INFO,
                borg_local_path=flexmock(),
            )
        )
        == ()
    )


def test_log_remaining_buffer_lines_with_log_level_equal_to_output_log_level_and_capture_process_yields_each_line():
    process = flexmock(stderr=flexmock(), args=flexmock())
    buffer_readers = {
        flexmock(): module.Buffer_reader(
            lines=(('hi', 'there'),),
            process=process,
        )
    }
    process_metadatas = {process: module.Process_metadata(last_lines=[], capture=True)}
    flexmock(module).should_receive('parse_log_line').with_args(
        line=str, log_level=object, elevate_stderr=False, borg_local_path=object, command=object
    ).and_return(flexmock()).twice()
    flexmock(module).should_receive('handle_log_record').and_return(
        flexmock(levelno=module.logging.INFO, getMessage=lambda: 'message')
    ).twice()

    assert tuple(
        module.log_remaining_buffer_lines(
            buffer_readers,
            process_metadatas,
            output_log_level=module.logging.INFO,
            borg_local_path=flexmock(),
        )
    ) == ('message', 'message')


def test_mask_command_secrets_masks_password_flag_value():
    assert module.mask_command_secrets(('cooldb', '--username', 'bob', '--password', 'pass')) == (
        'cooldb',
        '--username',
        'bob',
        '--password',
        '***',
    )


def test_mask_command_secrets_passes_through_other_commands():
    assert module.mask_command_secrets(('cooldb', '--username', 'bob')) == (
        'cooldb',
        '--username',
        'bob',
    )


@pytest.mark.parametrize(
    'full_command,input_file,output_file,environment,expected_result',
    (
        (('foo', 'bar'), None, None, None, 'foo bar'),
        (('foo', 'bar'), flexmock(name='input'), None, None, 'foo bar < input'),
        (('foo', 'bar'), None, flexmock(name='output'), None, 'foo bar > output'),
        (
            ('A',) * module.MAX_LOGGED_COMMAND_LENGTH,
            None,
            None,
            None,
            'A ' * (module.MAX_LOGGED_COMMAND_LENGTH // 2 - 2) + '...',
        ),
        (
            ('foo', 'bar'),
            flexmock(name='input'),
            flexmock(name='output'),
            None,
            'foo bar < input > output',
        ),
        (
            ('foo', 'bar'),
            None,
            None,
            {'UNKNOWN': 'secret', 'OTHER': 'thing'},
            'foo bar',
        ),
        (
            ('foo', 'bar'),
            None,
            None,
            {'PGTHING': 'secret', 'BORG_OTHER': 'thing'},
            'PGTHING=*** BORG_OTHER=*** foo bar',
        ),
    ),
)
def test_log_command_logs_command_constructed_from_arguments(
    full_command,
    input_file,
    output_file,
    environment,
    expected_result,
):
    flexmock(module).should_receive('mask_command_secrets').replace_with(lambda command: command)
    flexmock(module.logger).should_receive('debug').with_args(expected_result).once()

    module.log_command(full_command, input_file, output_file, environment)


def test_execute_command_calls_full_command():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output = module.execute_command(full_command)

    assert output is None


def test_execute_command_closes_file_descriptors_from_command():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == full_command

    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output = module.execute_command(full_command)

    assert output is None


def test_execute_command_with_error_closes_file_descriptors_from_command():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == full_command

    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_raise(subprocess.CalledProcessError(1, full_command, 'error')).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()

    with pytest.raises(subprocess.CalledProcessError):
        module.execute_command(full_command)


def test_execute_command_calls_full_command_with_output_file():
    full_command = ['foo', 'bar']
    output_file = flexmock(name='test')
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=output_file,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stderr=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output = module.execute_command(full_command, output_file=output_file)

    assert output is None


def test_execute_command_calls_full_command_without_capturing_output():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=None,
        stderr=None,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(wait=lambda: 0)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.SUCCESS)
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output = module.execute_command(full_command, output_file=module.DO_NOT_CAPTURE)

    assert output is None


def test_execute_command_calls_full_command_with_input_file():
    full_command = ['foo', 'bar']
    input_file = flexmock(name='test')
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=input_file,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output = module.execute_command(full_command, input_file=input_file)

    assert output is None


def test_execute_command_calls_full_command_with_shell_and_closes_file_descriptors():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == full_command

    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        ' '.join(full_command),
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=True,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output = module.execute_command(full_command, shell=True)

    assert output is None


def test_execute_command_calls_full_command_with_environment():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env={'a': 'b'},
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output = module.execute_command(full_command, environment={'a': 'b'})

    assert output is None


def test_execute_command_calls_closes_file_descriptors_from_environment():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == [*full_command, 'b']

    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env={'a': 'b'},
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output = module.execute_command(full_command, environment={'a': 'b'})

    assert output is None


def test_execute_command_calls_full_command_with_working_directory():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd='/working',
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output = module.execute_command(full_command, working_directory='/working')

    assert output is None


def test_execute_command_without_run_to_completion_returns_process():
    full_command = ['foo', 'bar']
    process = flexmock()
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    assert module.execute_command(full_command, run_to_completion=False) == process


def test_execute_command_and_capture_output_returns_stdout():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    process = flexmock()
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=None,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield('out')

    output_lines = tuple(module.execute_command_and_capture_output(full_command))

    assert output_lines == ('out',)


def test_execute_command_and_capture_output_closes_file_descriptors_from_command():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == full_command

    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    process = flexmock()
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=None,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield('out')

    output_lines = tuple(module.execute_command_and_capture_output(full_command))

    assert output_lines == ('out',)


def test_execute_command_and_capture_output_with_error_closes_file_descriptors_from_command():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == full_command

    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=None,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_raise(subprocess.CalledProcessError(1, full_command, 'error')).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()

    with pytest.raises(subprocess.CalledProcessError):
        tuple(module.execute_command_and_capture_output(full_command))


def test_execute_command_and_capture_output_with_capture_stderr_popens_stderr():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    process = flexmock()
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield('out')

    output_lines = tuple(
        module.execute_command_and_capture_output(full_command, capture_stderr=True)
    )

    assert output_lines == ('out',)


def test_execute_command_and_capture_output_with_borg_command_popens_stderr():
    full_command = ['borg', 'list']
    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(True)
    process = flexmock()
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield('out')

    output_lines = tuple(module.execute_command_and_capture_output(full_command))

    assert output_lines == ('out',)


def test_execute_command_and_capture_output_returns_output_when_process_error_is_not_considered_an_error():
    full_command = ['foo', 'bar']
    err_output = b'[]'
    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=None,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_raise(subprocess.CalledProcessError(1, full_command, err_output)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module).should_receive('interpret_exit_code').and_return(
        module.Exit_status.SUCCESS,
    ).once()
    flexmock(module.locale).should_receive('getpreferredencoding').and_return('UTF-8')

    output_lines = tuple(module.execute_command_and_capture_output(full_command))

    assert output_lines == ('[]',)


def test_execute_command_and_capture_output_raises_when_command_errors():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=None,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_raise(subprocess.CalledProcessError(2, full_command, 'error')).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module).should_receive('interpret_exit_code').and_return(
        module.Exit_status.ERROR,
    ).once()
    flexmock(module.locale).should_receive('getpreferredencoding').and_return('UTF-8')

    with pytest.raises(subprocess.CalledProcessError):
        tuple(module.execute_command_and_capture_output(full_command))


def test_execute_command_and_capture_output_with_shell_returns_output():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    process = flexmock()
    flexmock(module.subprocess).should_receive('Popen').with_args(
        'foo bar',
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=None,
        shell=True,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield('out')

    output_lines = tuple(module.execute_command_and_capture_output(full_command, shell=True))

    assert output_lines == ('out',)


def test_execute_command_and_capture_output_with_enviroment_returns_output():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    process = flexmock()
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=None,
        shell=False,
        env={'a': 'b'},
        cwd=None,
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield('out')

    output_lines = tuple(
        module.execute_command_and_capture_output(
            full_command,
            shell=False,
            environment={'a': 'b'},
        )
    )

    assert output_lines == ('out',)


def test_execute_command_and_capture_output_closes_file_descriptors_from_environment():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == [*full_command, 'b']

    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    process = flexmock()
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=None,
        shell=False,
        env={'a': 'b'},
        cwd=None,
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield('out')

    output_lines = tuple(
        module.execute_command_and_capture_output(
            full_command,
            shell=False,
            environment={'a': 'b'},
        )
    )

    assert output_lines == ('out',)


def test_execute_command_and_capture_output_returns_output_with_working_directory():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    flexmock(module).should_receive('command_is_borg').and_return(False)
    process = flexmock()
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=subprocess.PIPE,
        stderr=None,
        shell=False,
        env=None,
        cwd='/working',
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield('out')

    output_lines = tuple(
        module.execute_command_and_capture_output(
            full_command,
            shell=False,
            working_directory='/working',
        )
    )

    assert output_lines == ('out',)


def test_execute_command_with_processes_calls_full_command():
    full_command = ['foo', 'bar']
    processes = (flexmock(),)
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output_lines = tuple(module.execute_command_with_processes(full_command, processes))

    assert output_lines == ()


def test_execute_command_with_processes_closes_file_descriptors_from_command():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == full_command

    processes = (flexmock(),)
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output_lines = tuple(module.execute_command_with_processes(full_command, processes))

    assert output_lines == ()


def test_execute_command_with_processes_with_error_closes_file_descriptors_from_command():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == full_command

    process = flexmock(stdout=None, pid=999)
    processes = (process,)
    flexmock(module).should_receive('log_command')
    process.should_receive('poll')
    flexmock(module.psutil).should_receive('Process').with_args(999).and_return(
        flexmock(children=lambda recursive: [flexmock(kill=lambda: None)])
    )
    process.should_receive('kill')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_raise(subprocess.CalledProcessError(1, full_command, 'error')).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    with pytest.raises(subprocess.CalledProcessError):
        tuple(module.execute_command_with_processes(full_command, processes))


def test_execute_command_with_processes_returns_output_with_output_log_level_none():
    full_command = ['foo', 'bar']
    processes = (flexmock(),)
    flexmock(module).should_receive('log_command')
    process = flexmock(stdout=None)
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(process).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield('out')

    output_lines = tuple(
        module.execute_command_with_processes(full_command, processes, output_log_level=None)
    )

    assert output_lines == ('out',)


def test_execute_command_with_processes_calls_full_command_with_output_file():
    full_command = ['foo', 'bar']
    processes = (flexmock(),)
    output_file = flexmock(name='test')
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=output_file,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stderr=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output_lines = tuple(
        module.execute_command_with_processes(full_command, processes, output_file=output_file)
    )

    assert output_lines == ()


def test_execute_command_with_processes_calls_full_command_without_capturing_output():
    full_command = ['foo', 'bar']
    processes = (flexmock(),)
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=None,
        stderr=None,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(wait=lambda: 0)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module).should_receive('interpret_exit_code').and_return(module.Exit_status.SUCCESS)
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output_lines = tuple(
        module.execute_command_with_processes(
            full_command,
            processes,
            output_file=module.DO_NOT_CAPTURE,
        )
    )

    assert output_lines == ()


def test_execute_command_with_processes_calls_full_command_with_input_file():
    full_command = ['foo', 'bar']
    processes = (flexmock(),)
    input_file = flexmock(name='test')
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=input_file,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output_lines = tuple(
        module.execute_command_with_processes(full_command, processes, input_file=input_file)
    )

    assert output_lines == ()


def test_execute_command_with_processes_calls_full_command_with_shell():
    full_command = ['foo', 'bar']
    processes = (flexmock(),)
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        ' '.join(full_command),
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=True,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output_lines = tuple(module.execute_command_with_processes(full_command, processes, shell=True))

    assert output_lines == ()


def test_execute_command_with_processes_calls_full_command_with_environment():
    full_command = ['foo', 'bar']
    processes = (flexmock(),)
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env={'a': 'b'},
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output_lines = tuple(
        module.execute_command_with_processes(full_command, processes, environment={'a': 'b'})
    )

    assert output_lines == ()


def test_execute_command_with_processes_closes_file_descriptors_from_environment():
    full_command = ['foo', 'bar']

    def close_file_descriptors(references):
        assert list(references) == [*full_command, 'b']

    processes = (flexmock(),)
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env={'a': 'b'},
        cwd=None,
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors').replace_with(
        close_file_descriptors
    ).once()
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output_lines = tuple(
        module.execute_command_with_processes(full_command, processes, environment={'a': 'b'})
    )

    assert output_lines == ()


def test_execute_command_with_processes_calls_full_command_with_working_directory():
    full_command = ['foo', 'bar']
    processes = (flexmock(),)
    flexmock(module).should_receive('log_command')
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd='/working',
        close_fds=False,
    ).and_return(flexmock(stdout=None)).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').and_yield()

    output_lines = tuple(
        module.execute_command_with_processes(
            full_command,
            processes,
            working_directory='/working',
        )
    )

    assert output_lines == ()


def test_execute_command_with_processes_kills_processes_on_error():
    full_command = ['foo', 'bar']
    flexmock(module).should_receive('log_command')
    process = flexmock(stdout=flexmock(read=lambda count: None), pid=999)
    process.should_receive('poll')
    flexmock(module.psutil).should_receive('Process').with_args(999).and_return(
        flexmock(children=lambda recursive: [flexmock(kill=lambda: None)])
    )
    process.should_receive('kill').once()
    processes = (process,)
    flexmock(module.subprocess).should_receive('Popen').with_args(
        full_command,
        stdin=None,
        stdout=module.subprocess.PIPE,
        stderr=module.subprocess.PIPE,
        shell=False,
        env=None,
        cwd=None,
        close_fds=False,
    ).and_raise(subprocess.CalledProcessError(1, full_command, 'error')).once()
    flexmock(module.borgmatic.descriptor).should_receive('close_file_descriptors')
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module).should_receive('log_outputs').never()
    flexmock(module.borgmatic.descriptor).should_receive('close_process_file_descriptors').once()

    with pytest.raises(subprocess.CalledProcessError):
        tuple(module.execute_command_with_processes(full_command, processes))


def test_generator_reader_read_consumes_partial_chunks_across_multiple_reads():
    reader = module.Generator_reader(chunk for chunk in (b'abc', b'def', b'geh'))

    assert reader.read(2) == b'ab'
    assert reader.read(2) == b'cd'
    assert reader.read(2) == b'ef'


def test_generator_reader_read_consumes_multiple_chunks():
    reader = module.Generator_reader(chunk for chunk in (b'abc', b'def', b'geh'))

    assert reader.read(6) == b'abcdef'


def test_generator_reader_read_with_no_size_consumes_entire_generator():
    reader = module.Generator_reader(chunk for chunk in (b'abc', b'def', b'geh'))

    assert reader.read() == b'abcdefgeh'


def test_generator_reader_read_with_no_size_after_a_partial_read_consumes_rest():
    reader = module.Generator_reader(chunk for chunk in (b'abc', b'def', b'geh'))

    assert reader.read(2) == b'ab'
    assert reader.read() == b'cdefgeh'


def test_generator_reader_read_with_empty_size_returns_empty_bytes():
    reader = module.Generator_reader(chunk for chunk in (b'abc', b'def', b'geh'))

    assert reader.read(0) == b''


def test_generator_reader_read_with_too_large_size_consumes_entire_generator():
    reader = module.Generator_reader(chunk for chunk in (b'abc', b'def', b'geh'))

    assert reader.read(100) == b'abcdefgeh'


def test_generator_reader_read_past_end_of_generator_return_empty_bytes():
    reader = module.Generator_reader(chunk for chunk in (b'abc', b'def', b'geh'))

    assert reader.read() == b'abcdefgeh'
    assert reader.read() == b''


def test_generator_reader_close_drains_generator():
    generator = (chunk for chunk in (b'abc', b'def', b'geh'))
    reader = module.Generator_reader(generator)
    reader.close()

    assert not reader.buffer
    assert not reader.buffer_size
    assert tuple(generator) == ()
