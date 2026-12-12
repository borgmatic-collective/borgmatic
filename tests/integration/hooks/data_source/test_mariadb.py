import pytest

import borgmatic.execute
from borgmatic.hooks.data_source import mariadb as module


def test_make_defaults_file_options_produces_file_descriptor_that_execute_command_closes():
    options = module.make_defaults_file_options(username='root', password='trustsome1')

    borgmatic.execute.execute_command(['true', *options])

    # If the file descriptor is already closed (which it should be if execute_command() is doing its
    # job), then this second close should raise an OSError.
    with pytest.raises(OSError):
        module.os.close(options[0].file_descriptor)
