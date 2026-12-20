import argparse
import datetime
import itertools
import json
import logging
import os

import packaging.version

import borgmatic.borg.extract
import borgmatic.borg.info
import borgmatic.borg.repo_list
import borgmatic.config.paths
import borgmatic.execute

logger = logging.getLogger(__name__)


def make_bootstrap_config(bootstrap_arguments):
    '''
    Given the bootstrap arguments as an argparse.Namespace, return a corresponding config dict.
    '''
    return {
        # Without this glob, borgmatic will use a default archive name format based on hostname,
        # which might artificially limit the archives that borgmatic can bootstrap from.
        'match_archives': '*',
        'borgmatic_source_directory': bootstrap_arguments.borgmatic_source_directory,
        'local_path': bootstrap_arguments.local_path,
        'remote_path': bootstrap_arguments.remote_path,
        # In case the repo has been moved or is accessed from a different path at the point of
        # bootstrapping.
        'relocated_repo_access_is_ok': True,
        'ssh_command': bootstrap_arguments.ssh_command,
        'user_runtime_directory': bootstrap_arguments.user_runtime_directory,
    }


BORGMATIC_VERSION_INTRODUCING_CONFIG_PATHS_IN_BOOTSTRAP_DIRECTORY = packaging.version.parse(
    '2.2.3.dev0'
)
CONFIG_PATH_STRIP_COMPONENTS_COUNT_WITHOUT_BOOTSTRAP_DIRECTORY = 0


def load_config_paths_from_archive(
    repository_path,
    archive_name,
    config,
    local_borg_version,
    global_arguments,
    borgmatic_runtime_directory,
):
    '''
    Given a repository path, an archive name, a configuration dict, the local Borg version, the
    global arguments as an argparse.Namespace, and the borgmatic runtime directory, return a tuple
    of (config paths, strip components count), where the config paths are those from the
    manifest.json file in the borgmatic source directory or runtime directory within the repository
    archive, and the strip components count is the count of path components to strip from each
    config path after extraction.

    If the borgmatic version used to create the manifest is new enough, then also rewrite the
    configuration paths to the locations where newer versions of borgmatic put them in the archive.
    This rewriting is why the strip path components is necessary; without it, extracted paths would
    all be prefixed with, for instance, `borgmatic/bootstrap/`.

    Note that the rewritten config paths can contain a glob ("*") when the archive was made with an
    older version of Borg (<1.4) or borgmatic.

    Raise ValueError if the manifest JSON is missing, can't be decoded, or doesn't contain the
    expected configuration path data.
    '''
    # Probe for the manifest file in multiple locations, as the default location has moved to the
    # borgmatic runtime directory (which gets stored as just "/borgmatic" with Borg 1.4+). But we
    # still want to support reading the manifest from previously created archives as well.
    for base_directory in (
        '/borgmatic',
        borgmatic.config.paths.make_runtime_directory_glob(borgmatic_runtime_directory),
        borgmatic.config.paths.get_borgmatic_source_directory(config),
    ):
        borgmatic_manifest_path = 'sh:' + os.path.join(
            base_directory,
            'bootstrap',
            'manifest.json',
        )

        local_path = config.get('local_path', 'borg')
        extract_process = borgmatic.borg.extract.extract_archive(
            # Don't do a dry run on the extract, because that prevents reading of the manifest.
            False,
            repository_path,
            archive_name,
            [borgmatic_manifest_path],
            config,
            local_borg_version,
            global_arguments,
            local_path=local_path,
            remote_path=config.get('remote_path'),
            extract_to_stdout=True,
        )

        # Capture stdout while logging stderr.
        with borgmatic.logger.Log_prefix(None):  # Log command output without any prefix.
            manifest_json = '\n'.join(
                borgmatic.execute.log_outputs(
                    main_process=extract_process,
                    stream_processes=(),
                    exclude_stdouts=(),
                    output_log_level=None,
                    borg_local_path=local_path,
                    borg_exit_codes=config.get('borg_exit_codes'),
                )
            )

        if manifest_json:
            break
    else:
        raise ValueError(
            'Cannot read configuration paths from archive due to missing archive or bootstrap manifest',
        )

    try:
        manifest_data = json.loads(manifest_json)
    except json.JSONDecodeError as error:
        raise ValueError(
            f'Cannot read configuration paths from archive due to invalid bootstrap manifest JSON: {error}',
        )

    try:
        manifest_version = packaging.version.parse(manifest_data['borgmatic_version'])
    except (KeyError, packaging.version.InvalidVersion):
        raise ValueError(
            'Cannot read configuration paths from archive due to invalid bootstrap manifest ("borgmatic_version")',
        )

    try:
        config_paths = tuple(manifest_data['config_paths'])
    except KeyError:
        raise ValueError(
            'Cannot read configuration paths from archive due to invalid bootstrap manifest ("config_paths")',
        )

    logger.debug(f"Loading bootstrap configuration paths: {', '.join(config_paths)}")

    # If the borgmatic version used to create this manifest was from before the configuration path
    # layout change, then return the config paths as-is.
    if manifest_version < BORGMATIC_VERSION_INTRODUCING_CONFIG_PATHS_IN_BOOTSTRAP_DIRECTORY:
        return (config_paths, CONFIG_PATH_STRIP_COMPONENTS_COUNT_WITHOUT_BOOTSTRAP_DIRECTORY)

    # Otherwise, rewrite the configuration paths to be rooted in the bootstrap directory, which is
    # where newer versions of borgmatic put them in the archive.
    bootstrap_directory = os.path.join(base_directory, 'bootstrap')
    strip_components_count = len(bootstrap_directory.lstrip(os.path.sep).split(os.path.sep))

    return (
        tuple(
            os.path.join(bootstrap_directory, config_path.lstrip(os.path.sep))
            for config_path in config_paths
        ),
        strip_components_count,
    )


def run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version):
    '''
    Run the "bootstrap" action for the given repository.

    Raise ValueError if the bootstrap configuration could not be loaded.
    Raise CalledProcessError or OSError if Borg could not be run.
    '''
    config = make_bootstrap_config(bootstrap_arguments)

    if bootstrap_arguments.archive == 'latest':
        try:
            archives_data = json.loads(
                borgmatic.borg.info.display_archives_info(
                    bootstrap_arguments.repository,
                    config,
                    local_borg_version,
                    info_arguments=argparse.Namespace(archive=None, prefix=None, json=True),
                    global_arguments=global_arguments,
                    local_path=bootstrap_arguments.local_path,
                    remote_path=bootstrap_arguments.remote_path,
                )
            )['archives']

            def get_repo_archive_format(archive_data):
                return archive_data['command_line'][-1]

            def get_archive_start(archive_data):
                return datetime.datetime.fromisoformat(archive_data['start'])

            latest_archives = {
                repo_archive_format: max(archives_data, key=get_archive_start)['name']
                for repo_archive_format, archives_data in itertools.groupby(
                    sorted(archives_data, key=get_repo_archive_format),
                    key=get_repo_archive_format,
                )
                if not repo_archive_format.endswith('checkpoint')
            }
        except (json.JSONDecodeError, KeyError, IndexError):
            raise ValueError(
                f'Cannot determine the latest archive for {bootstrap_arguments.repository}'
            )

        if len(latest_archives) > 1:
            raise ValueError(
                f'The repository appears to have multiple "latest" archives, each with a different archive name format: {", ".join(sorted(latest_archives.values()))}. Please select one with --archive.'
            )

    archive_name = borgmatic.borg.repo_list.resolve_archive_name(
        bootstrap_arguments.repository,
        bootstrap_arguments.archive,
        config,
        local_borg_version,
        global_arguments,
        local_path=bootstrap_arguments.local_path,
        remote_path=bootstrap_arguments.remote_path,
    )

    with borgmatic.config.paths.Runtime_directory(config) as borgmatic_runtime_directory:
        (manifest_config_paths, strip_components_count) = load_config_paths_from_archive(
            bootstrap_arguments.repository,
            archive_name,
            config,
            local_borg_version,
            global_arguments,
            borgmatic_runtime_directory,
        )

    logger.info('Bootstrapping configuration files')

    borgmatic.borg.extract.extract_archive(
        global_arguments.dry_run,
        bootstrap_arguments.repository,
        archive_name,
        [
            f'sh:{config_path.lstrip(os.path.sep)}'
            if '*' in config_path
            else config_path.lstrip(os.path.sep)
            for config_path in manifest_config_paths
        ],
        dict(config, progress=bootstrap_arguments.progress or False),
        local_borg_version,
        global_arguments,
        local_path=bootstrap_arguments.local_path,
        remote_path=bootstrap_arguments.remote_path,
        extract_to_stdout=False,
        destination_path=bootstrap_arguments.destination,
        strip_components='all'
        if bootstrap_arguments.strip_components == 'all'
        else strip_components_count + (bootstrap_arguments.strip_components or 0),
    )
