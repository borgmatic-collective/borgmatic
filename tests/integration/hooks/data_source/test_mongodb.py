import pytest

import borgmatic.execute
from borgmatic.hooks.data_source import mongodb as module


def test_make_password_config_file_pipe_produces_file_descriptor_that_execute_command_closes():
    pipe_path = module.make_password_config_file_pipe('trustsome1')

    borgmatic.execute.execute_command(['true', pipe_path])

    # If the file descriptor is already closed (which it should be if execute_command() is doing its
    # job), then this second close should raise an OSError.
    with pytest.raises(OSError):
        module.os.close(pipe_path.file_descriptor)
