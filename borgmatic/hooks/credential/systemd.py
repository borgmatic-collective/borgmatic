import logging
import os
import re
import shlex
import subprocess

import borgmatic.execute

logger = logging.getLogger(__name__)


CREDENTIAL_NAME_PATTERN = re.compile(r'^[\w.-]+$')


def load_credential(hook_config, config, credential_parameters):
    '''
    Given the hook configuration dict, the configuration dict, and a credential parameters tuple
    containing a credential name to load, read the credential from the corresponding systemd
    credential file and return it.

    Raise ValueError if the credential name is invalid, the encrypted credentials ID is invalid, the
    credential file cannot be read, or when running outside of systemd and the systemd-creds command
    errors.
    '''
    try:
        (credential_name,) = credential_parameters
    except ValueError:
        name = ' '.join(credential_parameters)

        raise ValueError(f'Cannot load invalid credential name: "{name}"')

    # The pattern excludes "/" but it allows "."—hence the explicit ".." check to block path
    # traversal in the constructed path below.
    if not CREDENTIAL_NAME_PATTERN.match(credential_name) or credential_name == '..':
        raise ValueError(f'Cannot load invalid credential name: "{credential_name}"')

    credentials_directory = os.environ.get('CREDENTIALS_DIRECTORY')
    hook_config = hook_config or {}

    if not credentials_directory:
        logger.debug(
            f'Falling back to loading credential "{credential_name}" via systemd-creds because the systemd CREDENTIALS_DIRECTORY environment variable is not set'
        )

        encrypted_credentials_id = hook_config.get('encrypted_credentials_id')

        if encrypted_credentials_id and not CREDENTIAL_NAME_PATTERN.match(encrypted_credentials_id):
            raise ValueError(
                f'Cannot load credential using invalid encrypted_credentials_id: "{encrypted_credentials_id}"'
            )

        command = (
            *shlex.split(hook_config.get('systemd_creds_command', 'systemd-creds')),
            'decrypt',
            f'--name={credential_name}',
            os.path.join(
                hook_config.get('encrypted_credentials_directory', '/etc/credstore.encrypted'),
                credential_name.removeprefix(f'{encrypted_credentials_id}_')
                if encrypted_credentials_id
                else credential_name,
            ),
        )

        try:
            return '\n'.join(borgmatic.execute.execute_command_and_capture_output(command)).rstrip(
                os.linesep
            )
        except subprocess.CalledProcessError as error:
            raise ValueError(
                f'Cannot load credential "{credential_name}" with systemd-creds: {error}'
            )

    try:
        with open(
            os.path.join(credentials_directory, credential_name), encoding='utf-8'
        ) as credential_file:
            return credential_file.read().rstrip(os.linesep)
    except (FileNotFoundError, OSError) as error:
        logger.warning(error)

        raise ValueError(f'Cannot load credential "{credential_name}" from file: {error.filename}')
