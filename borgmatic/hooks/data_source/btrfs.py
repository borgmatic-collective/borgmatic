import collections
import contextlib
import functools
import logging
import os
import pathlib
import stat
import subprocess

import borgmatic.borg.pattern
import borgmatic.config.paths
import borgmatic.execute
import borgmatic.hooks.data_source.config
import borgmatic.hooks.data_source.limits
import borgmatic.hooks.data_source.snapshot

logger = logging.getLogger(__name__)


def use_streaming(hook_config, config):  # pragma: no cover
    '''
    Return whether dump streaming is used for this hook. (Spoiler: It isn't.)
    '''
    return False


BTRFS_SUBVOLUME_INODE_NUMBER = 256


@functools.cache
def path_is_a_subvolume(path):
    '''
    Given a path, return whether it is a Btrfs subvolume. Return False if the path doesn't exist.

    As a performance optimization, multiple calls to this function with the same path are cached.
    '''
    if path == os.environ.get('BTRFS_TEST_SUBVOLUME_PATH'):  # pragma: no cover
        return True

    try:
        return os.stat(path).st_ino == BTRFS_SUBVOLUME_INODE_NUMBER
    except FileNotFoundError:
        return False


@functools.cache
def get_subvolume_property(btrfs_command, subvolume_path, property_name):
    '''
    Given a btrfs command, a subvolume path, and a property name to lookup, return the value of the
    corresponding property.

    Raise subprocess.CalledProcessError if the btrfs command errors.

    As a performance optimization, multiple calls to this function with the same arguments are
    cached.
    '''
    output = '\n'.join(
        borgmatic.execute.execute_command_and_capture_output(
            (
                *btrfs_command.split(' '),
                'property',
                'get',
                '-t',  # Type.
                'subvol',
                subvolume_path,
                property_name,
            ),
            close_fds=True,
        )
    )

    try:
        value = output.strip().split('=')[1]
    except IndexError:
        raise ValueError(f'Invalid {btrfs_command} property output')

    return {
        'true': True,
        'false': False,
    }.get(value, value)


def get_containing_subvolume_path(btrfs_command, path):
    '''
    Given a btrfs command and a path, return the subvolume path that contains the given path (or is
    the same as the path).

    If there is no such subvolume path or the containing subvolume is read-only, return None.
    '''
    # Probe the given pattern's path and all of its parents, grandparents, etc. to try to find a
    # Btrfs subvolume.
    for candidate_path in (
        path,
        *tuple(str(ancestor) for ancestor in pathlib.PurePath(path).parents),
    ):
        if not path_is_a_subvolume(candidate_path):
            continue

        try:
            if get_subvolume_property(btrfs_command, candidate_path, 'ro'):
                logger.debug(f'Ignoring Btrfs subvolume {candidate_path} because it is read-only')

                return None

            logger.debug(f'Path {candidate_path} is a Btrfs subvolume')

            return candidate_path
        except subprocess.CalledProcessError as error:
            logger.debug(
                f'Error determining read-only status of Btrfs subvolume {candidate_path}: {error}',
            )

            return None

    return None


def get_all_subvolume_paths(btrfs_command, patterns, working_directory):
    '''
    Given a btrfs command, a sequence of patterns, and a working directory, get the sorted paths for
    all Btrfs subvolumes containing those patterns.
    '''
    return tuple(
        sorted(
            {
                os.path.normpath(subvolume_path)
                for pattern in patterns
                if pattern.type == borgmatic.borg.pattern.Pattern_type.ROOT
                if pattern.source == borgmatic.borg.pattern.Pattern_source.CONFIG
                for subvolume_path in (
                    get_containing_subvolume_path(
                        btrfs_command,
                        os.path.normpath(os.path.join(working_directory or '', pattern.path)),
                    ),
                )
                if subvolume_path
            }
        ),
    )


Subvolume = collections.namedtuple('Subvolume', ('path', 'contained_patterns'), defaults=((),))


def get_subvolumes(btrfs_command, patterns, working_directory):
    '''
    Given a Btrfs command to run, a sequence of configured patterns, and a working directory, find
    the intersection between the current Btrfs filesystem/subvolume paths and the paths of any
    patterns. The idea is that these pattern paths represent the requested subvolumes to snapshot.

    Only include subvolumes that contain at least one root pattern sourced from borgmatic
    configuration (as opposed to generated elsewhere in borgmatic).

    Return the result as a sequence of matching Subvolume instances.
    '''
    candidate_patterns = set(patterns or ())
    subvolumes = []

    # For each subvolume path, match it against the given patterns to find the subvolumes to
    # backup. Sort the subvolumes from longest to shortest mount points, so longer subvolumes get
    # a whack at the candidate pattern piñata before their parents do. (Patterns are consumed during
    # this process, so no two subvolumes end up with the same contained patterns.)
    for subvolume_path in reversed(
        get_all_subvolume_paths(btrfs_command, patterns, working_directory)
    ):
        subvolumes.extend(
            Subvolume(subvolume_path, contained_patterns)
            for contained_patterns in (
                borgmatic.hooks.data_source.snapshot.get_contained_patterns(
                    subvolume_path,
                    candidate_patterns,
                    working_directory,
                ),
            )
            if any(
                pattern.type == borgmatic.borg.pattern.Pattern_type.ROOT
                and pattern.source == borgmatic.borg.pattern.Pattern_source.CONFIG
                for pattern in contained_patterns
            )
        )

    return tuple(sorted(subvolumes, key=lambda subvolume: subvolume.path))


BORGMATIC_SNAPSHOT_BASE_DIRECTORY_NAME = '.borgmatic-snapshot'
BORGMATIC_SNAPSHOT_BASE_DIRECTORY_MODE = 0o700


Opened_directory = collections.namedtuple('Opened_directory', ('proc_path', 'file_descriptor'))


def make_snapshot_base_path(subvolume_path, already_exists=False):
    '''
    Given the path to a subvolume, make a corresponding snapshot "base" path for it (when
    already_exists is False). The base path is the parent/ancestor directory intended for holding
    the full snapshot path.

    Return a tuple of (the opened snapshot base directory as an Opened_directory instance, the
    subvolume as an Opened_directory instance).

    Raise FileExistsError if already_exists is False and the path already exists.
    Raise FileNotFoundError if already_exists is True and the path doesn't exist.
    Raise ValueError if the newly created snapshot base path has unexpected permissions.

    The returned base path in the Opened_directory is of the form "/proc/self/fd/123" where "123" is
    its file descriptor. This ensures that the path created here is the same path that callers
    use—without being subject to rename attacks even on untrusted subvolumes. The cost is that any
    calls to external processes using this path need to make sure to pass the open file descriptor,
    and the caller is responsible for closing it when done (and also closing the subvolume file
    descriptor).
    '''
    # Make the base directory within the subvolume path. Btrfs snapshots have to be on the same
    # Btrfs filesystem as the subvolume being snapshotted, which is why we make it here. (An
    # alternative would be to make it somewhere in an ancestor path on the same filesystem, but
    # making it right here within the subvolume provides built-in namespacing; there might be
    # multiple Btrfs subvolume snapshots.)
    subvolume_file_descriptor = os.open(subvolume_path, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW)

    try:
        os.set_inheritable(subvolume_file_descriptor, True)

        if not already_exists:
            os.mkdir(
                BORGMATIC_SNAPSHOT_BASE_DIRECTORY_NAME,
                mode=BORGMATIC_SNAPSHOT_BASE_DIRECTORY_MODE,
                dir_fd=subvolume_file_descriptor,
            )

        # Verify that file descriptor is owned by the current user and of the expected mode. This guards
        # against an attacker trying to rename the directory out from under us between its creation and
        # the following open(). An attacker running as another (non-root) user can't create a bogus
        # directory owned by us, even in a parent subvolume they have write permission to. And because
        # we're operating based on the directory's file descriptor rather than its path, we're not
        # subject to any subsequent rename attacks either—as long as callers use our returned proc-based
        # path to do anything with the snapshot.
        snapshot_base_file_descriptor = os.open(
            BORGMATIC_SNAPSHOT_BASE_DIRECTORY_NAME,
            os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW,
            dir_fd=subvolume_file_descriptor,
        )

        try:
            os.set_inheritable(snapshot_base_file_descriptor, True)
            snapshot_base_proc_path = f'/proc/self/fd/{snapshot_base_file_descriptor}'

            # Protect against an odd umask that causes the mkdir() above to create the file with an
            # unexpected mode.
            if not already_exists:
                os.chmod(snapshot_base_proc_path, mode=BORGMATIC_SNAPSHOT_BASE_DIRECTORY_MODE)

            base_status = os.fstat(snapshot_base_file_descriptor)

            if (
                not stat.S_ISDIR(base_status.st_mode)
                or base_status.st_uid != os.geteuid()
                or stat.S_IMODE(base_status.st_mode) != BORGMATIC_SNAPSHOT_BASE_DIRECTORY_MODE
            ):
                raise ValueError(
                    f'Snapshot base directory at {os.path.join(subvolume_path, BORGMATIC_SNAPSHOT_BASE_DIRECTORY_NAME)} has unexpected permissions'
                )

            return (
                Opened_directory(snapshot_base_proc_path, snapshot_base_file_descriptor),
                Opened_directory(
                    f'/proc/self/fd/{subvolume_file_descriptor}', subvolume_file_descriptor
                ),
            )
        except (OSError, ValueError):
            os.close(snapshot_base_file_descriptor)

            raise

    except (OSError, ValueError):
        os.close(subvolume_file_descriptor)

        raise


def make_snapshot_exclude_pattern(snapshot_path):  # pragma: no cover
    '''
    Given the path to a snapshot, make a corresponding exclude pattern for its embedded snapshot
    base directory. This is to work around a quirk of Btrfs: If you make a snapshot path as a child
    directory of a subvolume, then the snapshot's own initial directory component shows up as an
    empty directory within the snapshot itself. For instance, if you have a Btrfs subvolume at /mnt
    and make a snapshot of it at:

        /proc/self/fd/3/mnt

    ... then the snapshot itself will have an empty directory at:

        /proc/self/fd/3/mnt/.borgmatic-snapshot

    So to prevent that from ending up in the Borg archive, this function produces an exclude pattern
    to exclude that path.
    '''
    return borgmatic.borg.pattern.Pattern(
        os.path.join(
            snapshot_path,
            BORGMATIC_SNAPSHOT_BASE_DIRECTORY_NAME,
        ),
        borgmatic.borg.pattern.Pattern_type.NO_RECURSE,
        borgmatic.borg.pattern.Pattern_style.FNMATCH,
        source=borgmatic.borg.pattern.Pattern_source.HOOK,
    )


def make_borg_snapshot_pattern(
    snapshot_base_path, root_subvolume_path_fragment, pattern, working_directory
):
    '''
    Given a snapshot base path, a root subvolume path fragment to tack onto it (or empty string), a
    pattern as a borgmatic.borg.pattern.Pattern instance whose path is inside the corresponding
    subvolume, and a working directory, return a new Pattern with its path rewritten to be in a
    snapshot path intended for giving to Borg. Use the given working directory in the rewritten path
    if the pattern's path is relative.

    Move any initial caret in a regular expression pattern path to the beginning, so as not to break
    the regular expression.
    '''
    initial_caret = (
        '^'
        if pattern.style == borgmatic.borg.pattern.Pattern_style.REGULAR_EXPRESSION
        and pattern.path.startswith('^')
        else ''
    )

    rewritten_path = initial_caret + os.path.join(
        snapshot_base_path,
        root_subvolume_path_fragment,
        (
            working_directory.lstrip(os.path.sep)
            if working_directory and not os.path.isabs(pattern.path)
            else ''
        ),
        # Use the Borg 1.4+ "slashdot" hack to prevent the snapshot path prefix from getting
        # included in the archive—but only if there's not already a slashdot hack present in the
        # pattern.
        (
            ''
            if f'{os.path.sep}.{os.path.sep}' in pattern.path
            or pattern.path.startswith(f'.{os.path.sep}')
            else '.'
        ),
        # Included so that the source directory ends up in the Borg archive at its "original" path.
        pattern.path.lstrip('^').lstrip(os.path.sep),
    )

    return borgmatic.borg.pattern.Pattern(
        rewritten_path,
        pattern.type,
        pattern.style,
        pattern.device,
        source=borgmatic.borg.pattern.Pattern_source.HOOK,
    )


def snapshot_subvolume(btrfs_command, subvolume_path, snapshot_path):  # pragma: no cover
    '''
    Given a Btrfs command to run, the path to a subvolume, and the path for a snapshot, create a new
    Btrfs snapshot of the subvolume.
    '''
    os.makedirs(os.path.dirname(snapshot_path), mode=0o700, exist_ok=True)

    borgmatic.execute.execute_command(
        (
            *btrfs_command.split(' '),
            'subvolume',
            'snapshot',
            subvolume_path,
            snapshot_path,
        ),
        output_log_level=logging.DEBUG,
        # Necessary for any "/proc/self/fd/..." snapshot paths to work.
        close_fds=False,
    )


def dump_data_sources(
    hook_config,
    config,
    config_paths,
    borgmatic_runtime_directory,
    patterns,
    dry_run,
):
    '''
    Given a Btrfs configuration dict, a configuration dict, the borgmatic configuration file paths,
    the borgmatic runtime directory, the configured patterns, and whether this is a dry run,
    auto-detect and snapshot any Btrfs subvolume paths listed in the given patterns. Also update
    those patterns, replacing subvolume paths with corresponding snapshot directories so they get
    stored in the Borg archive instead.

    Return an empty sequence, since there are no ongoing dump processes from this hook.

    If this is a dry run, then don't actually snapshot anything.

    This function intentionally leaks the open snapshot base path file descriptor (referenced by
    `/proc` path within the updated patterns) so that downstream code including Borg can access it.
    '''
    dry_run_label = ' (dry run; not actually snapshotting anything)' if dry_run else ''
    logger.info(f'Snapshotting Btrfs subvolumes{dry_run_label}')
    borgmatic.hooks.data_source.limits.raise_number_of_files_resource_limit()

    if 'findmnt_command' in hook_config:
        logger.warning(
            'The Btrfs "findmnt_command" option is deprecated and will be removed from a future release; findmnt is no longer used',
        )

    # Based on the configured patterns, determine Btrfs subvolumes to backup. Only consider those
    # patterns that came from actual user configuration (as opposed to, say, other hooks).
    btrfs_command = hook_config.get('btrfs_command', 'btrfs')
    working_directory = borgmatic.config.paths.get_working_directory(config)
    subvolumes = get_subvolumes(btrfs_command, patterns, working_directory)

    if not subvolumes:
        logger.warning(f'No Btrfs subvolumes found to snapshot{dry_run_label}')

    # Snapshot each subvolume, rewriting patterns to use their snapshot paths.
    for subvolume in subvolumes:
        logger.debug(f'Creating Btrfs snapshot for {subvolume.path} subvolume')

        if dry_run:
            continue

        (snapshot_base_directory, subvolume_directory) = make_snapshot_base_path(subvolume.path)

        try:
            # The subvolume path components are included so that the snapshot ends up in the Borg
            # archive at the "original" subvolume path.
            snapshot_path = os.path.join(
                snapshot_base_directory.proc_path,
                # The "root" special case is to avoid a collision between the existing snapshot base
                # directory and the actual snapshot path. But since it's part of the snapshot path,
                # it also has to be added to the rewritten patterns below.
                subvolume.path.strip(os.path.sep) or 'root',
            )

            snapshot_subvolume(btrfs_command, subvolume_directory.proc_path, snapshot_path)
        finally:
            os.close(subvolume_directory.file_descriptor)

        for pattern in subvolume.contained_patterns:
            snapshot_pattern = make_borg_snapshot_pattern(
                snapshot_base_directory.proc_path,
                'root' if subvolume.path == os.path.sep else '',
                pattern,
                working_directory,
            )
            borgmatic.hooks.data_source.config.replace_pattern(patterns, pattern, snapshot_pattern)

        borgmatic.hooks.data_source.config.inject_pattern(
            patterns, make_snapshot_exclude_pattern(snapshot_path)
        )

    return []


def delete_snapshot(btrfs_command, snapshot_path):  # pragma: no cover
    '''
    Given a Btrfs command to run and the name of a snapshot path, delete it.
    '''
    borgmatic.execute.execute_command(
        (
            *btrfs_command.split(' '),
            'subvolume',
            'delete',
            snapshot_path,
        ),
        output_log_level=logging.DEBUG,
        # Necessary for any "/proc/self/fd/..." snapshot paths to work.
        close_fds=False,
    )


def remove_data_source_dumps(hook_config, config, borgmatic_runtime_directory, patterns, dry_run):
    '''
    Given a Btrfs configuration dict, a configuration dict, the borgmatic runtime directory, the
    configured patterns, and whether this is a dry run, delete any Btrfs snapshots created by
    borgmatic. If this is a dry run or Btrfs isn't configured in borgmatic's configuration, then
    don't actually remove anything.
    '''
    if hook_config is None:
        return

    dry_run_label = ' (dry run; not actually removing anything)' if dry_run else ''

    btrfs_command = hook_config.get('btrfs_command', 'btrfs')

    try:
        all_subvolumes = get_subvolumes(
            btrfs_command, patterns, borgmatic.config.paths.get_working_directory(config)
        )
    except FileNotFoundError as error:
        logger.debug(f'Could not find "{error.filename}" command')
        return
    except subprocess.CalledProcessError as error:
        logger.debug(error)
        return

    # Reversing the sorted subvolumes ensures that we remove longer paths of child subvolumes before
    # the shorter paths of parent subvolumes.
    for subvolume in reversed(all_subvolumes):
        try:
            (snapshot_base_directory, subvolume_directory) = make_snapshot_base_path(
                subvolume.path, already_exists=True
            )
        except FileNotFoundError:
            continue

        try:
            subvolume_path_fragment = subvolume.path.strip(os.path.sep) or 'root'
            snapshot_path = os.path.join(snapshot_base_directory.proc_path, subvolume_path_fragment)

            logger.debug(
                f'Looking for snapshots to remove at {snapshot_path}{dry_run_label}',
            )

            logger.debug(f'Deleting Btrfs snapshot {snapshot_path}{dry_run_label}')

            if dry_run:
                continue

            if os.path.isdir(snapshot_path):
                try:
                    delete_snapshot(btrfs_command, snapshot_path)
                except FileNotFoundError:
                    logger.debug(f'Could not find "{btrfs_command}" command')
                    return
                except subprocess.CalledProcessError as error:
                    logger.debug(error)
                    return

            path_fragment = os.path.dirname(subvolume_path_fragment)

            # Individually remove each empty directory between the snapshot path and the snapshot
            # base directory, then remove that too. We're doing this carefully (using file
            # descriptors, etc.) in order to avoid rename attacks.
            while path_fragment:
                with contextlib.suppress(FileNotFoundError):
                    os.rmdir(path_fragment, dir_fd=snapshot_base_directory.file_descriptor)
                path_fragment = os.path.dirname(path_fragment)

            with contextlib.suppress(FileNotFoundError):
                os.rmdir(
                    BORGMATIC_SNAPSHOT_BASE_DIRECTORY_NAME,
                    dir_fd=subvolume_directory.file_descriptor,
                )
        finally:
            os.close(snapshot_base_directory.file_descriptor)
            os.close(subvolume_directory.file_descriptor)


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
    Restores aren't implemented, because stored files can be extracted directly with "extract".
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
    Restores aren't implemented, because stored files can be extracted directly with "extract".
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
    Restores aren't implemented, because stored files can be extracted directly with "extract".
    '''
    raise NotImplementedError()
