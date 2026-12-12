import pytest

import borgmatic.execute
from borgmatic.borg import environment as module


def test_make_environment_produces_file_descriptor_that_execute_command_closes():
    environment = borgmatic.borg.environment.make_environment({'encryption_passphrase': 'test'})

    borgmatic.execute.execute_command(['true'], environment=environment)

    # If the file descriptor is already closed (which it should be if execute_command() is doing its
    # job), then this second close should raise an OSError.
    with pytest.raises(OSError):
        module.os.close(environment['BORG_PASSPHRASE_FD'].file_descriptor)
