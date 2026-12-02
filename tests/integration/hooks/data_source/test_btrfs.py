from flexmock import flexmock

from borgmatic.borg.pattern import Pattern, Pattern_style, Pattern_type
from borgmatic.hooks.data_source import btrfs as module


def test_dump_data_sources_snapshots_each_subvolume_and_updates_patterns():
    patterns = [
        Pattern('/foo'),
        Pattern('/mnt/subvol1'),
        Pattern('/mnt/subvol1/.cache', Pattern_type.EXCLUDE),
        Pattern('/mnt/subvol2'),
    ]
    config = {'btrfs': {}}
    flexmock(module).should_receive('get_subvolumes').and_return(
        (
            module.Subvolume(
                '/mnt/subvol1',
                contained_patterns=(
                    Pattern('/mnt/subvol1'),
                    Pattern('/mnt/subvol1/.cache', Pattern_type.EXCLUDE),
                ),
            ),
            module.Subvolume('/mnt/subvol2', contained_patterns=(Pattern('/mnt/subvol2'),)),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args('/mnt/subvol1').and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args('/mnt/subvol2').and_return(
        (
            module.Opened_directory('/proc/self/fd/6', 6),
            module.Opened_directory('/proc/self/fd/5', 5),
        ),
    )
    flexmock(module).should_receive('snapshot_subvolume').with_args(
        'btrfs',
        '/proc/self/fd/3',
        '/proc/self/fd/4/mnt/subvol1',
    ).once()
    flexmock(module).should_receive('snapshot_subvolume').with_args(
        'btrfs',
        '/proc/self/fd/5',
        '/proc/self/fd/6/mnt/subvol2',
    ).once()
    flexmock(module.os).should_receive('rmdir')
    flexmock(module.os).should_receive('close')

    assert (
        module.dump_data_sources(
            hook_config=config['btrfs'],
            config=config,
            config_paths=('test.yaml',),
            borgmatic_runtime_directory='/run/borgmatic',
            patterns=patterns,
            dry_run=False,
        )
        == []
    )

    assert patterns == [
        Pattern(
            '/proc/self/fd/6/mnt/subvol2/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
        Pattern(
            '/proc/self/fd/4/mnt/subvol1/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
        Pattern('/foo'),
        Pattern('/proc/self/fd/4/./mnt/subvol1'),
        Pattern('/proc/self/fd/4/./mnt/subvol1/.cache', Pattern_type.EXCLUDE),
        Pattern('/proc/self/fd/6/./mnt/subvol2'),
    ]
    assert config == {
        'btrfs': {},
    }
