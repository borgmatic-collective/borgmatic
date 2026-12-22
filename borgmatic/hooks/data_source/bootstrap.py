import contextlib
import glob
import importlib
import itertools
import json
import logging
import os
import shutil

import borgmatic.borg.pattern
import borgmatic.config.paths
import borgmatic.hooks.data_source.config

logger = logging.getLogger(__name__)


def use_streaming(hook_config, config):  # pragma: no cover
    '''
    Return whether dump streaming is used for this hook. (Spoiler: It isn't.)
    '''
    return False


MAXIMUM_CONFIG_SYMLINKS_TO_FOLLOW = 10


def resolve_config_path_symlinks(path):
    '''
    Given a path, resolve and yield each successive symlink until the final non-symlink target. If
    the given path isn't a symlink, then just yield it.

    The purpose of this is to ensure that configuration files that are behind a symbolic link (or
    several) actually get backed up.

    Raise ValueError if we have to follow too many symlinks without getting to the final target.
    '''
    original_path = os.path.normpath(path)

    for _ in range(MAXIMUM_CONFIG_SYMLINKS_TO_FOLLOW):
        yield path

        if not os.path.islink(path):
            return

        path = os.path.normpath(os.path.join(os.path.dirname(path), os.readlink(path)))

    raise ValueError(f'Too many symlinks to follow for configuration path: {original_path}')


MANIFEST_FILENAME = 'manifest.json'


def copy_ownership(source_path, destination_path):
    '''
    Given a source path, copy its ownership (user and group) to the given destination path. This is
    best effort, so if we're not running as root and the current user doesn't have permission to
    copy the ownership, don't raise. Symlinks are not followed on either path.
    '''
    with contextlib.suppress(OSError):
        source_stat = os.stat(source_path, follow_symlinks=False)

        os.chown(
            destination_path,
            source_stat.st_uid,
            source_stat.st_gid,
            follow_symlinks=False,
        )


def copy_configuration_files(config_paths, bootstrap_path):
    '''
    Copy the given configuration file paths into the given bootstrap path, preserving symlinks and
    duplicating the original filesystem hierarchy (but ownership is copied best effort).

    For instance, if one of the configuration paths is /etc/borgmatic/config.yaml and the bootstrap
    path is /run/borgmatic/bootstrap, then copy the configuration file to:
    /run/borgmatic/bootstrap/etc/borgmatic/config.yaml.

    The purpose of this is make the configuration files available at a single, consistent location
    within the archive that's not (entirely) dependent on their source paths.
    '''
    for raw_config_path in config_paths:
        config_path = os.path.normpath(raw_config_path)
        config_path_components = config_path.split(os.path.sep)

        # Matches any config path with the final component matching MANIFEST_FILENAME, even though
        # there's only a risk of collision with the actual manifest if it's at the root.
        if config_path_components[-1] == MANIFEST_FILENAME:
            raise ValueError(f'Invalid configuration filename: {raw_config_path}')

        # For each path component before the final configuration filename, make a corresponding
        # directory in the bootstrap directory.
        for position in range(len(config_path_components) - 1):
            config_path_fragment = os.path.sep.join(config_path_components[: position + 1])

            if not config_path_fragment:
                continue

            destination_fragment = os.path.join(
                bootstrap_path, config_path_fragment.lstrip(os.path.sep)
            )

            os.makedirs(destination_fragment, exist_ok=True)

            # On macOS, copystat() can fail e.g. on directories with file flags like SF_NOUNLINK.
            # So fall back to copymode(), so at minimum the mode gets copied. This mirrors the
            # best-effort approach of copy_ownership() below.
            try:
                shutil.copystat(config_path_fragment, destination_fragment)
            except OSError:
                shutil.copymode(config_path_fragment, destination_fragment)

            copy_ownership(config_path_fragment, destination_fragment)

        # Copy the final configuration file.
        destination_config_path = os.path.join(bootstrap_path, config_path.lstrip(os.path.sep))
        shutil.copy2(
            config_path,
            destination_config_path,
            follow_symlinks=False,
        )
        copy_ownership(config_path, destination_config_path)


def dump_data_sources(
    hook_config,
    config,
    config_paths,
    borgmatic_runtime_directory,
    patterns,
    dry_run,
):
    '''
    Given a bootstrap configuration dict, a configuration dict, the borgmatic configuration file
    paths, the borgmatic runtime directory, the configured patterns, and whether this is a dry run,
    create a borgmatic manifest file to store the paths of the configuration files used to create
    the archive. But skip this if the bootstrap store_config_files option is False or if this is a
    dry run.

    If any configuration paths are symlinks, then store each symlink along with any destination
    paths as well.

    Return an empty sequence, since there are no ongoing dump processes from this hook.
    '''
    if hook_config and hook_config.get('store_config_files') is False:
        return []

    borgmatic_manifest_path = os.path.join(
        borgmatic_runtime_directory,
        'bootstrap',
        MANIFEST_FILENAME,
    )

    resolved_config_paths = tuple(
        itertools.chain.from_iterable(resolve_config_path_symlinks(path) for path in config_paths)
    )

    if dry_run:
        return []

    os.makedirs(os.path.dirname(borgmatic_manifest_path), exist_ok=True)

    with open(borgmatic_manifest_path, 'w', encoding='utf-8') as manifest_file:
        json.dump(
            {
                'borgmatic_version': importlib.metadata.version('borgmatic'),
                'config_paths': resolved_config_paths,
            },
            manifest_file,
        )

    bootstrap_path = os.path.join(borgmatic_runtime_directory, 'bootstrap')
    copy_configuration_files(resolved_config_paths, bootstrap_path)

    borgmatic.hooks.data_source.config.inject_pattern(
        patterns,
        borgmatic.borg.pattern.Pattern(
            bootstrap_path,
            source=borgmatic.borg.pattern.Pattern_source.HOOK,
        ),
    )

    return []


def remove_data_source_dumps(hook_config, config, borgmatic_runtime_directory, patterns, dry_run):
    '''
    Given a bootstrap configuration dict, a configuration dict, the borgmatic runtime directory, the
    configured patterns, and whether this is a dry run, then remove the manifest file created above.
    If this is a dry run, then don't actually remove anything.
    '''
    dry_run_label = ' (dry run; not actually removing anything)' if dry_run else ''

    bootstrap_glob = os.path.join(
        borgmatic.config.paths.replace_temporary_subdirectory_with_glob(
            os.path.normpath(borgmatic_runtime_directory),
        ),
        'bootstrap',
    )
    logger.debug(
        f'Looking for bootstrap files to remove in {bootstrap_glob}{dry_run_label}',
    )

    for bootstrap_directory in glob.glob(bootstrap_glob):
        logger.debug(f'Removing bootstrap files in {bootstrap_directory}{dry_run_label}')

        if dry_run:
            continue

        with contextlib.suppress(FileNotFoundError):
            shutil.rmtree(bootstrap_directory)


def make_data_source_dump_patterns(
    hook_config,
    config,
    borgmatic_runtime_directory,
    name=None,
    hostname=None,
    port=None,
    container=None,
    label=None,
):  # pragma: no cover
    '''
    Restores are implemented via the separate, purpose-specific "bootstrap" action rather than the
    generic "restore".
    '''
    return ()


def extract_data_source_dump(
    hook_config,
    config,
    repository,
    local_borg_version,
    global_arguments,
    local_path,
    remote_path,
    archive_name,
    data_source,
    borgmatic_runtime_directory,
):  # pragma: no cover
    '''
    Extracts are implemented via the separate, purpose-specific "bootstrap" action rather than the
    generic "restore".
    '''
    raise NotImplementedError()


def load_data_source_dump_manifest(
    hook_config,
    config,
    repository,
    local_borg_version,
    global_arguments,
    local_path,
    remote_path,
    archive_name,
    data_source,
    borgmatic_runtime_directory,
):  # pragma: no cover
    '''
    This hook doesn't use a per-dump manifest.
    '''
    return


def restore_data_source_dump(
    hook_config,
    config,
    data_source,
    dry_run,
    extract_process,
    manifest,
    connection_params,
    borgmatic_runtime_directory,
):  # pragma: no cover
    '''
    Restores are implemented via the separate, purpose-specific "bootstrap" action rather than the
    generic "restore".
    '''
    raise NotImplementedError()
