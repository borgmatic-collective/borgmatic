import pytest
from flexmock import flexmock

from borgmatic.borg.pattern import Pattern, Pattern_source, Pattern_style, Pattern_type
from borgmatic.hooks.data_source import btrfs as module


def test_path_is_a_subvolume_with_btrfs_inode_returns_true():
    module.path_is_a_subvolume.cache_clear()
    flexmock(module.os).should_receive('stat').and_return(
        flexmock(st_ino=module.BTRFS_SUBVOLUME_INODE_NUMBER)
    )

    assert module.path_is_a_subvolume('/mnt0') is True


def test_path_is_a_subvolume_with_non_btrfs_inode_returns_false():
    module.path_is_a_subvolume.cache_clear()
    flexmock(module.os).should_receive('stat').and_return(flexmock(st_ino=12345))

    assert module.path_is_a_subvolume('/mnt0') is False


def test_path_is_a_subvolume_caches_result_after_first_call():
    module.path_is_a_subvolume.cache_clear()
    flexmock(module.os).should_receive('stat').and_return(
        flexmock(st_ino=module.BTRFS_SUBVOLUME_INODE_NUMBER)
    ).once()

    assert module.path_is_a_subvolume('/mnt0') is True
    assert module.path_is_a_subvolume('/mnt0') is True


def test_path_is_a_subvolume_with_missing_path_returns_false():
    module.path_is_a_subvolume.cache_clear()
    flexmock(module.os).should_receive('stat').and_raise(FileNotFoundError)

    assert module.path_is_a_subvolume('/mnt0') is False


def test_get_subvolume_property_with_invalid_btrfs_output_errors():
    module.get_subvolume_property.cache_clear()
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield('invalid')

    with pytest.raises(ValueError):
        module.get_subvolume_property('btrfs', '/foo', 'ro')


def test_get_subvolume_property_with_true_output_returns_true_bool():
    module.get_subvolume_property.cache_clear()
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield('ro=true')

    assert module.get_subvolume_property('btrfs', '/foo', 'ro') is True


def test_get_subvolume_property_with_false_output_returns_false_bool():
    module.get_subvolume_property.cache_clear()
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield('ro=false')

    assert module.get_subvolume_property('btrfs', '/foo', 'ro') is False


def test_get_subvolume_property_passes_through_general_value():
    module.get_subvolume_property.cache_clear()
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield('thing=value')

    assert module.get_subvolume_property('btrfs', '/foo', 'thing') == 'value'


def test_get_subvolume_property_caches_result_after_first_call():
    module.get_subvolume_property.cache_clear()
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield('thing=value').once()

    assert module.get_subvolume_property('btrfs', '/foo', 'thing') == 'value'
    assert module.get_subvolume_property('btrfs', '/foo', 'thing') == 'value'


def test_get_containing_subvolume_path_with_subvolume_self_returns_it():
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar/baz').and_return(
        True
    )
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar').never()
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo').never()
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/').never()
    flexmock(module).should_receive('get_subvolume_property').and_return(False)

    assert module.get_containing_subvolume_path('btrfs', '/foo/bar/baz') == '/foo/bar/baz'


def test_get_containing_subvolume_path_with_subvolume_parent_returns_it():
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar/baz').and_return(
        False
    )
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar').and_return(True)
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo').never()
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/').never()
    flexmock(module).should_receive('get_subvolume_property').and_return(False)

    assert module.get_containing_subvolume_path('btrfs', '/foo/bar/baz') == '/foo/bar'


def test_get_containing_subvolume_path_with_subvolume_grandparent_returns_it():
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar/baz').and_return(
        False
    )
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar').and_return(False)
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo').and_return(True)
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/').never()
    flexmock(module).should_receive('get_subvolume_property').and_return(False)

    assert module.get_containing_subvolume_path('btrfs', '/foo/bar/baz') == '/foo'


def test_get_containing_subvolume_path_without_subvolume_ancestor_returns_none():
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar/baz').and_return(
        False
    )
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar').and_return(False)
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo').and_return(False)
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/').and_return(False)
    flexmock(module).should_receive('get_subvolume_property').and_return(False)

    assert module.get_containing_subvolume_path('btrfs', '/foo/bar/baz') is None


def test_get_containing_subvolume_path_with_read_only_subvolume_returns_none():
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar/baz').and_return(
        True
    )
    flexmock(module).should_receive('get_subvolume_property').and_return(True)

    assert module.get_containing_subvolume_path('btrfs', '/foo/bar/baz') is None


def test_get_containing_subvolume_path_with_read_only_error_returns_none():
    flexmock(module).should_receive('path_is_a_subvolume').with_args('/foo/bar/baz').and_return(
        True
    )
    flexmock(module).should_receive('get_subvolume_property').and_raise(
        module.subprocess.CalledProcessError(1, 'wtf')
    )

    assert module.get_containing_subvolume_path('btrfs', '/foo/bar/baz') is None


def test_get_all_subvolume_paths_skips_non_root_and_non_config_patterns():
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/foo'
    ).never()
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/bar'
    ).and_return('/bar').once()
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/baz'
    ).never()

    assert module.get_all_subvolume_paths(
        'btrfs',
        (
            module.borgmatic.borg.pattern.Pattern(
                '/foo',
                type=module.borgmatic.borg.pattern.Pattern_type.ROOT,
                source=module.borgmatic.borg.pattern.Pattern_source.HOOK,
            ),
            module.borgmatic.borg.pattern.Pattern(
                '/bar',
                type=module.borgmatic.borg.pattern.Pattern_type.ROOT,
                source=module.borgmatic.borg.pattern.Pattern_source.CONFIG,
            ),
            module.borgmatic.borg.pattern.Pattern(
                '/baz',
                type=module.borgmatic.borg.pattern.Pattern_type.INCLUDE,
                source=module.borgmatic.borg.pattern.Pattern_source.CONFIG,
            ),
        ),
        working_directory=None,
    ) == ('/bar',)


def test_get_all_subvolume_paths_skips_non_btrfs_patterns():
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/foo'
    ).and_return(None).once()
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/bar'
    ).and_return('/bar').once()

    assert module.get_all_subvolume_paths(
        'btrfs',
        (
            module.borgmatic.borg.pattern.Pattern(
                '/foo',
                type=module.borgmatic.borg.pattern.Pattern_type.ROOT,
                source=module.borgmatic.borg.pattern.Pattern_source.CONFIG,
            ),
            module.borgmatic.borg.pattern.Pattern(
                '/bar',
                type=module.borgmatic.borg.pattern.Pattern_type.ROOT,
                source=module.borgmatic.borg.pattern.Pattern_source.CONFIG,
            ),
        ),
        working_directory=None,
    ) == ('/bar',)


def test_get_all_subvolume_paths_sorts_subvolume_paths():
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/foo'
    ).and_return('/foo').once()
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/bar'
    ).and_return('/bar').once()
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/baz'
    ).and_return('/baz').once()

    assert module.get_all_subvolume_paths(
        'btrfs',
        (
            module.borgmatic.borg.pattern.Pattern(
                '/foo',
                type=module.borgmatic.borg.pattern.Pattern_type.ROOT,
                source=module.borgmatic.borg.pattern.Pattern_source.CONFIG,
            ),
            module.borgmatic.borg.pattern.Pattern(
                '/bar',
                type=module.borgmatic.borg.pattern.Pattern_type.ROOT,
                source=module.borgmatic.borg.pattern.Pattern_source.CONFIG,
            ),
            module.borgmatic.borg.pattern.Pattern(
                '/baz',
                type=module.borgmatic.borg.pattern.Pattern_type.ROOT,
                source=module.borgmatic.borg.pattern.Pattern_source.CONFIG,
            ),
        ),
        working_directory=None,
    ) == ('/bar', '/baz', '/foo')


def test_get_all_subvolume_paths_applies_working_directory_to_relative_paths():
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/working/foo'
    ).and_return('/working/foo').once()
    flexmock(module).should_receive('get_containing_subvolume_path').with_args(
        'btrfs', '/bar'
    ).and_return('/bar').once()

    assert module.get_all_subvolume_paths(
        'btrfs',
        (
            module.borgmatic.borg.pattern.Pattern(
                'foo',
                type=module.borgmatic.borg.pattern.Pattern_type.ROOT,
                source=module.borgmatic.borg.pattern.Pattern_source.CONFIG,
            ),
            module.borgmatic.borg.pattern.Pattern(
                '/bar',
                type=module.borgmatic.borg.pattern.Pattern_type.ROOT,
                source=module.borgmatic.borg.pattern.Pattern_source.CONFIG,
            ),
        ),
        working_directory='/working',
    ) == ('/bar', '/working/foo')


def test_get_subvolumes_collects_subvolumes_matching_patterns():
    flexmock(module).should_receive('get_all_subvolume_paths').and_return(('/mnt1', '/mnt2'))

    contained_pattern = Pattern(
        '/mnt1',
        type=Pattern_type.ROOT,
        source=Pattern_source.CONFIG,
    )
    flexmock(module.borgmatic.hooks.data_source.snapshot).should_receive(
        'get_contained_patterns',
    ).with_args('/mnt1', object, working_directory=None).and_return((contained_pattern,))
    flexmock(module.borgmatic.hooks.data_source.snapshot).should_receive(
        'get_contained_patterns',
    ).with_args('/mnt2', object, working_directory=None).and_return(())

    assert module.get_subvolumes(
        'btrfs',
        patterns=[
            Pattern('/mnt1'),
            Pattern('/mnt3'),
        ],
        working_directory=None,
    ) == (module.Subvolume('/mnt1', contained_patterns=(contained_pattern,)),)


def test_get_subvolumes_skips_non_root_patterns():
    flexmock(module).should_receive('get_all_subvolume_paths').and_return(('/mnt1', '/mnt2'))

    flexmock(module.borgmatic.hooks.data_source.snapshot).should_receive(
        'get_contained_patterns',
    ).with_args('/mnt1', object, working_directory=None).and_return(
        (
            Pattern(
                '/mnt1',
                type=Pattern_type.EXCLUDE,
                source=Pattern_source.CONFIG,
            ),
        ),
    )
    flexmock(module.borgmatic.hooks.data_source.snapshot).should_receive(
        'get_contained_patterns',
    ).with_args('/mnt2', object, working_directory=None).and_return(())

    assert (
        module.get_subvolumes(
            'btrfs',
            patterns=[
                Pattern('/mnt1'),
                Pattern('/mnt3'),
            ],
            working_directory=None,
        )
        == ()
    )


def test_get_subvolumes_skips_non_config_patterns():
    flexmock(module).should_receive('get_all_subvolume_paths').and_return(('/mnt1', '/mnt2'))

    flexmock(module.borgmatic.hooks.data_source.snapshot).should_receive(
        'get_contained_patterns',
    ).with_args('/mnt1', object, working_directory=None).and_return(
        (
            Pattern(
                '/mnt1',
                type=Pattern_type.ROOT,
                source=Pattern_source.HOOK,
            ),
        ),
    )
    flexmock(module.borgmatic.hooks.data_source.snapshot).should_receive(
        'get_contained_patterns',
    ).with_args('/mnt2', object, working_directory=None).and_return(())

    assert (
        module.get_subvolumes(
            'btrfs',
            patterns=[
                Pattern('/mnt1'),
                Pattern('/mnt3'),
            ],
            working_directory=None,
        )
        == ()
    )


def test_make_snapshot_base_path_returns_proc_based_path_with_file_descriptor():
    flexmock(module.os).should_receive('open').with_args('/foo/bar', object).and_return(
        subvolume_file_descriptor := 3
    )
    flexmock(module.os).should_receive('set_inheritable').with_args(subvolume_file_descriptor, True)
    flexmock(module.os).should_receive('mkdir').with_args(
        '.borgmatic-snapshot', mode=object, dir_fd=subvolume_file_descriptor
    )
    flexmock(module.os).should_receive('open').with_args(
        '.borgmatic-snapshot',
        object,
        dir_fd=3,
    ).and_return(base_file_descriptor := 4)
    flexmock(module.os).should_receive('set_inheritable').with_args(base_file_descriptor, True)
    flexmock(module.os).should_receive('chmod').with_args('/proc/self/fd/4', mode=0o700)
    base_status = flexmock(st_mode=flexmock(), st_uid=1000)
    flexmock(module.os).should_call('fstat')
    flexmock(module.os).should_receive('fstat').with_args(base_file_descriptor).and_return(
        base_status
    )
    flexmock(module.stat).should_receive('S_ISDIR').and_return(True)
    flexmock(module.os).should_receive('geteuid').and_return(1000)
    flexmock(module.stat).should_receive('S_IMODE').and_return(0o700)

    assert module.make_snapshot_base_path('/foo/bar') == (
        module.Opened_directory('/proc/self/fd/4', base_file_descriptor),
        module.Opened_directory('/proc/self/fd/3', subvolume_file_descriptor),
    )


def test_make_snapshot_base_path_passes_through_mkdir_file_exists_error():
    flexmock(module.os).should_receive('open').with_args('/foo/bar', object).and_return(
        subvolume_file_descriptor := 3
    )
    flexmock(module.os).should_receive('set_inheritable').with_args(subvolume_file_descriptor, True)
    flexmock(module.os).should_receive('mkdir').with_args(
        '.borgmatic-snapshot', mode=object, dir_fd=subvolume_file_descriptor
    ).and_raise(FileExistsError)
    flexmock(module.os).should_receive('open').with_args(
        '.borgmatic-snapshot',
        object,
        dir_fd=3,
    ).never()
    flexmock(module.os).should_receive('close').with_args(subvolume_file_descriptor).once()

    with pytest.raises(FileExistsError):
        module.make_snapshot_base_path('/foo/bar')


def test_make_snapshot_base_path_with_already_exists_skips_mkdir_and_chmod():
    flexmock(module.os).should_receive('open').with_args('/foo/bar', object).and_return(
        subvolume_file_descriptor := 3
    )
    flexmock(module.os).should_receive('set_inheritable').with_args(subvolume_file_descriptor, True)
    flexmock(module.os).should_receive('mkdir').never()
    flexmock(module.os).should_receive('open').with_args(
        '.borgmatic-snapshot',
        object,
        dir_fd=3,
    ).and_return(base_file_descriptor := 4)
    flexmock(module.os).should_receive('set_inheritable').with_args(base_file_descriptor, True)
    flexmock(module.os).should_receive('chmod').never()
    base_status = flexmock(st_mode=flexmock(), st_uid=1000)
    flexmock(module.os).should_call('fstat')
    flexmock(module.os).should_receive('fstat').with_args(base_file_descriptor).and_return(
        base_status
    )
    flexmock(module.stat).should_receive('S_ISDIR').and_return(True)
    flexmock(module.os).should_receive('geteuid').and_return(1000)
    flexmock(module.stat).should_receive('S_IMODE').and_return(0o700)

    assert module.make_snapshot_base_path('/foo/bar', already_exists=True) == (
        module.Opened_directory('/proc/self/fd/4', base_file_descriptor),
        module.Opened_directory('/proc/self/fd/3', subvolume_file_descriptor),
    )


def test_make_snapshot_base_path_with_already_exists_passes_through_open_file_not_found_error():
    flexmock(module.os).should_receive('open').with_args('/foo/bar', object).and_return(
        subvolume_file_descriptor := 3
    )
    flexmock(module.os).should_receive('set_inheritable').with_args(subvolume_file_descriptor, True)
    flexmock(module.os).should_receive('mkdir').never()
    flexmock(module.os).should_receive('open').with_args(
        '.borgmatic-snapshot',
        object,
        dir_fd=3,
    ).and_raise(FileNotFoundError)
    flexmock(module.os).should_receive('close').with_args(subvolume_file_descriptor).once()

    with pytest.raises(FileNotFoundError):
        assert module.make_snapshot_base_path('/foo/bar', already_exists=True)


def test_make_snapshot_base_path_with_non_directory_base_path_raises():
    flexmock(module.os).should_receive('open').with_args('/foo/bar', object).and_return(
        subvolume_file_descriptor := 3
    )
    flexmock(module.os).should_receive('set_inheritable').with_args(subvolume_file_descriptor, True)
    flexmock(module.os).should_receive('mkdir').with_args(
        '.borgmatic-snapshot', mode=object, dir_fd=subvolume_file_descriptor
    )
    flexmock(module.os).should_receive('open').with_args(
        '.borgmatic-snapshot',
        object,
        dir_fd=3,
    ).and_return(base_file_descriptor := 4)
    flexmock(module.os).should_receive('set_inheritable').with_args(base_file_descriptor, True)
    flexmock(module.os).should_receive('chmod').with_args('/proc/self/fd/4', mode=0o700)
    base_status = flexmock(st_mode=flexmock(), st_uid=1000)
    flexmock(module.os).should_call('fstat')
    flexmock(module.os).should_receive('fstat').with_args(base_file_descriptor).and_return(
        base_status
    )
    flexmock(module.stat).should_receive('S_ISDIR').and_return(False)
    flexmock(module.os).should_receive('geteuid').never()
    flexmock(module.stat).should_receive('S_IMODE').never()
    flexmock(module.os).should_receive('close').with_args(base_file_descriptor).once()
    flexmock(module.os).should_receive('close').with_args(subvolume_file_descriptor).once()

    with pytest.raises(ValueError):
        assert module.make_snapshot_base_path('/foo/bar')


def test_make_snapshot_base_path_with_non_matching_base_path_owner_raises():
    flexmock(module.os).should_receive('open').with_args('/foo/bar', object).and_return(
        subvolume_file_descriptor := 3
    )
    flexmock(module.os).should_receive('set_inheritable').with_args(subvolume_file_descriptor, True)
    flexmock(module.os).should_receive('mkdir').with_args(
        '.borgmatic-snapshot', mode=object, dir_fd=subvolume_file_descriptor
    )
    flexmock(module.os).should_receive('open').with_args(
        '.borgmatic-snapshot',
        object,
        dir_fd=3,
    ).and_return(base_file_descriptor := 4)
    flexmock(module.os).should_receive('set_inheritable').with_args(base_file_descriptor, True)
    flexmock(module.os).should_receive('chmod').with_args('/proc/self/fd/4', mode=0o700)
    base_status = flexmock(st_mode=flexmock(), st_uid=1000)
    flexmock(module.os).should_call('fstat')
    flexmock(module.os).should_receive('fstat').with_args(base_file_descriptor).and_return(
        base_status
    )
    flexmock(module.stat).should_receive('S_ISDIR').and_return(True)
    flexmock(module.os).should_receive('geteuid').and_return(0)
    flexmock(module.stat).should_receive('S_IMODE').never()
    flexmock(module.os).should_receive('close').with_args(base_file_descriptor).once()
    flexmock(module.os).should_receive('close').with_args(subvolume_file_descriptor).once()

    with pytest.raises(ValueError):
        assert module.make_snapshot_base_path('/foo/bar')


def test_make_snapshot_base_path_with_non_matching_base_path_mode_raises():
    flexmock(module.os).should_receive('open').with_args('/foo/bar', object).and_return(
        subvolume_file_descriptor := 3
    )
    flexmock(module.os).should_receive('set_inheritable').with_args(subvolume_file_descriptor, True)
    flexmock(module.os).should_receive('mkdir').with_args(
        '.borgmatic-snapshot', mode=object, dir_fd=subvolume_file_descriptor
    )
    flexmock(module.os).should_receive('open').with_args(
        '.borgmatic-snapshot',
        object,
        dir_fd=3,
    ).and_return(base_file_descriptor := 4)
    flexmock(module.os).should_receive('set_inheritable').with_args(base_file_descriptor, True)
    flexmock(module.os).should_receive('chmod').with_args('/proc/self/fd/4', mode=0o700)
    base_status = flexmock(st_mode=flexmock(), st_uid=1000)
    flexmock(module.os).should_call('fstat')
    flexmock(module.os).should_receive('fstat').with_args(base_file_descriptor).and_return(
        base_status
    )
    flexmock(module.stat).should_receive('S_ISDIR').and_return(True)
    flexmock(module.os).should_receive('geteuid').and_return(1000)
    flexmock(module.stat).should_receive('S_IMODE').and_return(0o777)
    flexmock(module.os).should_receive('close').with_args(base_file_descriptor).once()
    flexmock(module.os).should_receive('close').with_args(subvolume_file_descriptor).once()

    with pytest.raises(ValueError):
        assert module.make_snapshot_base_path('/foo/bar')


@pytest.mark.parametrize(
    'snapshot_base_path,subvolume_path_fragment,pattern,working_directory,expected_pattern',
    (
        (
            '/proc/self/fd/3',
            '',
            Pattern('/foo/bar/baz'),
            None,
            Pattern('/proc/self/fd/3/./foo/bar/baz'),
        ),
        ('/proc/self/fd/3', '', Pattern('/foo/bar'), None, Pattern('/proc/self/fd/3/./foo/bar')),
        (
            '/proc/self/fd/3',
            '',
            Pattern('^/foo/bar', Pattern_type.INCLUDE, Pattern_style.REGULAR_EXPRESSION),
            None,
            Pattern(
                '^/proc/self/fd/3/./foo/bar',
                Pattern_type.INCLUDE,
                Pattern_style.REGULAR_EXPRESSION,
            ),
        ),
        (
            '/proc/self/fd/3',
            '',
            Pattern('/foo/bar', Pattern_type.INCLUDE, Pattern_style.REGULAR_EXPRESSION),
            None,
            Pattern(
                '/proc/self/fd/3/./foo/bar',
                Pattern_type.INCLUDE,
                Pattern_style.REGULAR_EXPRESSION,
            ),
        ),
        ('/proc/self/fd/3/root', '', Pattern('/foo'), None, Pattern('/proc/self/fd/3/root/./foo')),
        ('/proc/self/fd/3/root', '', Pattern('/'), None, Pattern('/proc/self/fd/3/root/./')),
        (
            '/proc/self/fd/3',
            '',
            Pattern('/foo/bar/./baz'),
            None,
            Pattern('/proc/self/fd/3/foo/bar/./baz'),
        ),
        ('/proc/self/fd/3/root', '', Pattern('/./'), None, Pattern('/proc/self/fd/3/root/./')),
        ('/proc/self/fd/3/root', '', Pattern('./'), None, Pattern('/proc/self/fd/3/root/./')),
        (
            '/proc/self/fd/3/root',
            '',
            Pattern('foo'),
            '/mnt',
            Pattern('/proc/self/fd/3/root/mnt/./foo'),
        ),
        (
            '/proc/self/fd/3',
            'root',
            Pattern('/foo/bar'),
            '/mnt',
            Pattern('/proc/self/fd/3/root/./foo/bar'),
        ),
        (
            '/proc/self/fd/3',
            'root',
            Pattern('/mnt/bar'),
            '/mnt',
            Pattern('/proc/self/fd/3/root/./mnt/bar'),
        ),
    ),
)
def test_make_borg_snapshot_pattern_includes_slashdot_hack_and_stripped_pattern_path(
    snapshot_base_path,
    subvolume_path_fragment,
    pattern,
    working_directory,
    expected_pattern,
):
    assert (
        module.make_borg_snapshot_pattern(
            snapshot_base_path, subvolume_path_fragment, pattern, working_directory
        )
        == expected_pattern
    )


def test_dump_data_sources_snapshots_each_subvolume_and_replaces_patterns():
    flexmock(module.borgmatic.hooks.data_source.limits).should_receive(
        'raise_number_of_files_resource_limit'
    )
    patterns = [Pattern('/foo'), Pattern('/mnt/subvol1'), Pattern('/mnt/subvol2')]
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (
            module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),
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
    flexmock(module.os).should_receive('close')
    flexmock(module).should_receive('make_snapshot_exclude_pattern').with_args(
        '/proc/self/fd/4/mnt/subvol1',
    ).and_return(
        Pattern(
            '/proc/self/fd/4/mnt/subvol1/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    )
    flexmock(module).should_receive('make_snapshot_exclude_pattern').with_args(
        '/proc/self/fd/6/mnt/subvol2',
    ).and_return(
        Pattern(
            '/proc/self/fd/6/mnt/subvol2/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    )
    flexmock(module).should_receive('make_borg_snapshot_pattern').with_args(
        '/proc/self/fd/4',
        '',
        object,
        working_directory=None,
    ).and_return(Pattern('/proc/self/fd/4/mnt/subvol1'))
    flexmock(module).should_receive('make_borg_snapshot_pattern').with_args(
        '/proc/self/fd/6',
        '',
        object,
        working_directory=None,
    ).and_return(Pattern('/proc/self/fd/6/mnt/subvol2'))
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('replace_pattern').with_args(
        object,
        Pattern('/mnt/subvol1'),
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/4/mnt/subvol1',
            source=module.borgmatic.borg.pattern.Pattern_source.HOOK,
        ),
    ).once()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('replace_pattern').with_args(
        object,
        Pattern('/mnt/subvol2'),
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/6/mnt/subvol2',
            source=module.borgmatic.borg.pattern.Pattern_source.HOOK,
        ),
    ).once()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').with_args(
        object,
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/4/mnt/subvol1/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    ).once()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').with_args(
        object,
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/6/mnt/subvol2/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    ).once()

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

    assert config == {
        'btrfs': {},
    }


def test_dump_data_sources_with_root_subvolume_special_cases_its_snapshot_path():
    flexmock(module.borgmatic.hooks.data_source.limits).should_receive(
        'raise_number_of_files_resource_limit'
    )
    patterns = [Pattern('/foo'), Pattern('/')]
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (module.Subvolume('/', contained_patterns=(Pattern('/mnt/subvol1'),)),),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args('/').and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module).should_receive('snapshot_subvolume').with_args(
        'btrfs',
        '/proc/self/fd/3',
        '/proc/self/fd/4/root',
    ).once()
    flexmock(module.os).should_receive('close')
    flexmock(module).should_receive('make_snapshot_exclude_pattern').with_args(
        '/proc/self/fd/4/root',
    ).and_return(
        Pattern(
            '/proc/self/fd/4/root/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    )
    flexmock(module).should_receive('make_borg_snapshot_pattern').with_args(
        '/proc/self/fd/4',
        'root',
        object,
        working_directory=None,
    ).and_return(Pattern('/proc/self/fd/4/root'))
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('replace_pattern').with_args(
        object,
        Pattern('/mnt/subvol1'),
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/4/root',
            source=module.borgmatic.borg.pattern.Pattern_source.HOOK,
        ),
    ).once()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').with_args(
        object,
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/4/root/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    ).once()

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

    assert config == {
        'btrfs': {},
    }


def test_dump_data_sources_uses_custom_btrfs_command_in_commands():
    flexmock(module.borgmatic.hooks.data_source.limits).should_receive(
        'raise_number_of_files_resource_limit'
    )
    patterns = [Pattern('/foo'), Pattern('/mnt/subvol1')]
    config = {'btrfs': {'btrfs_command': '/usr/local/bin/btrfs'}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args('/mnt/subvol1').and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module).should_receive('snapshot_subvolume').with_args(
        '/usr/local/bin/btrfs',
        '/proc/self/fd/3',
        '/proc/self/fd/4/mnt/subvol1',
    ).once()
    flexmock(module.os).should_receive('close')
    flexmock(module).should_receive('make_snapshot_exclude_pattern').with_args(
        '/proc/self/fd/4/mnt/subvol1',
    ).and_return(
        Pattern(
            '/proc/self/fd/4/mnt/subvol1/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    )
    flexmock(module).should_receive('make_borg_snapshot_pattern').with_args(
        '/proc/self/fd/4',
        '',
        object,
        working_directory=None,
    ).and_return(Pattern('/proc/self/fd/4/mnt/subvol1'))
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('replace_pattern').with_args(
        object,
        Pattern('/mnt/subvol1'),
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/4/mnt/subvol1',
            source=module.borgmatic.borg.pattern.Pattern_source.HOOK,
        ),
    ).once()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').with_args(
        object,
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/4/mnt/subvol1/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    ).once()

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

    assert config == {
        'btrfs': {
            'btrfs_command': '/usr/local/bin/btrfs',
        },
    }


def test_dump_data_sources_with_findmnt_command_warns():
    flexmock(module.borgmatic.hooks.data_source.limits).should_receive(
        'raise_number_of_files_resource_limit'
    )
    patterns = [Pattern('/foo'), Pattern('/mnt/subvol1')]
    config = {'btrfs': {'findmnt_command': '/usr/local/bin/findmnt'}}
    flexmock(module.logger).should_receive('warning').once()
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').with_args(
        'btrfs',
        patterns,
        None,
    ).and_return(
        (module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),),
    ).once()
    flexmock(module).should_receive('make_snapshot_base_path').with_args('/mnt/subvol1').and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module).should_receive('snapshot_subvolume').with_args(
        'btrfs',
        '/proc/self/fd/3',
        '/proc/self/fd/4/mnt/subvol1',
    ).once()
    flexmock(module.os).should_receive('close')
    flexmock(module).should_receive('make_snapshot_exclude_pattern').with_args(
        '/proc/self/fd/4/mnt/subvol1',
    ).and_return(
        Pattern(
            '/proc/self/fd/4/mnt/subvol1/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    )
    flexmock(module).should_receive('make_borg_snapshot_pattern').with_args(
        '/proc/self/fd/4',
        '',
        object,
        working_directory=None,
    ).and_return(Pattern('/proc/self/fd/4/mnt/subvol1'))
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('replace_pattern').with_args(
        object,
        Pattern('/mnt/subvol1'),
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/4/mnt/subvol1',
            source=module.borgmatic.borg.pattern.Pattern_source.HOOK,
        ),
    ).once()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').with_args(
        object,
        module.borgmatic.borg.pattern.Pattern(
            '/proc/self/fd/4/mnt/subvol1/.borgmatic-snapshot',
            Pattern_type.NO_RECURSE,
            Pattern_style.FNMATCH,
        ),
    ).once()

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

    assert config == {
        'btrfs': {
            'findmnt_command': '/usr/local/bin/findmnt',
        },
    }


def test_dump_data_sources_with_dry_run_skips_snapshot_and_patterns_update():
    flexmock(module.borgmatic.hooks.data_source.limits).should_receive(
        'raise_number_of_files_resource_limit'
    )
    patterns = [Pattern('/foo'), Pattern('/mnt/subvol1')]
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),),
    )
    flexmock(module).should_receive('make_snapshot_base_path').never()
    flexmock(module).should_receive('snapshot_subvolume').never()
    flexmock(module.os).should_receive('close')
    flexmock(module).should_receive('make_snapshot_exclude_pattern').never()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('replace_pattern').never()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').never()

    assert (
        module.dump_data_sources(
            hook_config=config['btrfs'],
            config=config,
            config_paths=('test.yaml',),
            borgmatic_runtime_directory='/run/borgmatic',
            patterns=patterns,
            dry_run=True,
        )
        == []
    )

    assert config == {'btrfs': {}}


def test_dump_data_sources_without_matching_subvolumes_skips_snapshot_and_patterns_update():
    flexmock(module.borgmatic.hooks.data_source.limits).should_receive(
        'raise_number_of_files_resource_limit'
    )
    patterns = [Pattern('/foo'), Pattern('/mnt/subvol1')]
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(())
    flexmock(module).should_receive('make_snapshot_base_path').never()
    flexmock(module).should_receive('snapshot_subvolume').never()
    flexmock(module).should_receive('make_snapshot_exclude_pattern').never()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('replace_pattern').never()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').never()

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

    assert config == {'btrfs': {}}


def test_remove_data_source_dumps_deletes_snapshots():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (
            module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),
            module.Subvolume('/mnt/subvol2', contained_patterns=(Pattern('/mnt/subvol2'),)),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol1', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol2', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/6', 6),
            module.Opened_directory('/proc/self/fd/5', 5),
        ),
    )
    flexmock(module.os.path).should_receive('isdir').with_args(
        '/proc/self/fd/4/mnt/subvol1',
    ).and_return(True)
    flexmock(module.os.path).should_receive('isdir').with_args(
        '/proc/self/fd/6/mnt/subvol2',
    ).and_return(True)
    flexmock(module).should_receive('delete_snapshot').with_args(
        'btrfs',
        '/proc/self/fd/4/mnt/subvol1',
    ).once()
    flexmock(module).should_receive('delete_snapshot').with_args(
        'btrfs',
        '/proc/self/fd/6/mnt/subvol2',
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        'mnt',
        dir_fd=4,
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        '.borgmatic-snapshot',
        dir_fd=3,
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        'mnt',
        dir_fd=6,
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        '.borgmatic-snapshot',
        dir_fd=5,
    ).once()
    flexmock(module.os).should_receive('close')

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_dumps_skips_missing_subvolumes():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (
            module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),
            module.Subvolume('/mnt/subvol2', contained_patterns=(Pattern('/mnt/subvol2'),)),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol1', already_exists=True
    ).and_raise(FileNotFoundError)
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol2', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/6', 6),
            module.Opened_directory('/proc/self/fd/5', 5),
        ),
    )
    flexmock(module.os.path).should_receive('isdir').with_args(
        '/proc/self/fd/6/mnt/subvol2',
    ).and_return(True)
    flexmock(module).should_receive('delete_snapshot').with_args(
        'btrfs',
        '/proc/self/fd/6/mnt/subvol2',
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        'mnt',
        dir_fd=6,
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        '.borgmatic-snapshot',
        dir_fd=5,
    ).once()
    flexmock(module.os).should_receive('close')

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_dumps_without_hook_configuration_bails():
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').never()
    flexmock(module).should_receive('make_snapshot_base_path').never()
    flexmock(module).should_receive('delete_snapshot').never()
    flexmock(module.os).should_receive('rmdir').never()

    module.remove_data_source_dumps(
        hook_config=None,
        config={'source_directories': '/mnt/subvolume'},
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_dumps_with_get_subvolumes_file_not_found_error_bails():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_raise(FileNotFoundError)
    flexmock(module).should_receive('make_snapshot_base_path').never()
    flexmock(module).should_receive('delete_snapshot').never()
    flexmock(module.os).should_receive('rmdir').never()

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_dumps_with_get_subvolumes_called_process_error_bails():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_raise(
        module.subprocess.CalledProcessError(1, 'command', 'error'),
    )
    flexmock(module).should_receive('make_snapshot_base_path').never()
    flexmock(module).should_receive('delete_snapshot').never()
    flexmock(module.os).should_receive('rmdir').never()

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_dumps_with_dry_run_skips_deletes():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (
            module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),
            module.Subvolume('/mnt/subvol2', contained_patterns=(Pattern('/mnt/subvol2'),)),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol1', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol2', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/6', 6),
            module.Opened_directory('/proc/self/fd/5', 5),
        ),
    )
    flexmock(module.os).should_receive('close')
    flexmock(module.os.path).should_receive('isdir').never()
    flexmock(module).should_receive('delete_snapshot').never()
    flexmock(module.os).should_receive('rmdir').never()

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=True,
    )


def test_remove_data_source_dumps_without_subvolumes_skips_deletes():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(())
    flexmock(module).should_receive('make_snapshot_base_path').never()
    flexmock(module).should_receive('delete_snapshot').never()
    flexmock(module.os).should_receive('rmdir').never()

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_without_snapshots_skips_deletes_but_still_cleans_up_directories():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (
            module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),
            module.Subvolume('/mnt/subvol2', contained_patterns=(Pattern('/mnt/subvol2'),)),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol1', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol2', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/6', 6),
            module.Opened_directory('/proc/self/fd/5', 5),
        ),
    )
    flexmock(module.os.path).should_receive('isdir').with_args(
        '/proc/self/fd/4/mnt/subvol1'
    ).and_return(False)
    flexmock(module.os.path).should_receive('isdir').with_args(
        '/proc/self/fd/6/mnt/subvol2'
    ).and_return(False)
    flexmock(module).should_receive('delete_snapshot').never()
    flexmock(module.os).should_receive('rmdir').with_args(
        'mnt',
        dir_fd=4,
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        '.borgmatic-snapshot',
        dir_fd=3,
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        'mnt',
        dir_fd=6,
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        '.borgmatic-snapshot',
        dir_fd=5,
    ).once()
    flexmock(module.os).should_receive('close')

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_dumps_with_delete_snapshot_file_not_found_error_bails():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (
            module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),
            module.Subvolume('/mnt/subvol2', contained_patterns=(Pattern('/mnt/subvol2'),)),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol1', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol2', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/6', 6),
            module.Opened_directory('/proc/self/fd/5', 5),
        ),
    )
    flexmock(module.os.path).should_receive('isdir').with_args(
        '/proc/self/fd/4/mnt/subvol1',
    ).and_return(True)
    flexmock(module.os.path).should_receive('isdir').with_args(
        '/proc/self/fd/6/mnt/subvol2',
    ).and_return(True)
    flexmock(module).should_receive('delete_snapshot').and_raise(FileNotFoundError)
    flexmock(module.os).should_receive('rmdir').never()
    flexmock(module.os).should_receive('close')

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_dumps_with_delete_snapshot_called_process_error_bails():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (
            module.Subvolume('/mnt/subvol1', contained_patterns=(Pattern('/mnt/subvol1'),)),
            module.Subvolume('/mnt/subvol2', contained_patterns=(Pattern('/mnt/subvol2'),)),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol1', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/mnt/subvol2', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/6', 6),
            module.Opened_directory('/proc/self/fd/5', 5),
        ),
    )
    flexmock(module.os.path).should_receive('isdir').with_args(
        '/proc/self/fd/4/mnt/subvol1',
    ).and_return(True)
    flexmock(module.os.path).should_receive('isdir').with_args(
        '/proc/self/fd/6/mnt/subvol2',
    ).and_return(True)
    flexmock(module).should_receive('delete_snapshot').and_raise(
        module.subprocess.CalledProcessError(1, 'command', 'error'),
    )
    flexmock(module.os).should_receive('rmdir').never()
    flexmock(module.os).should_receive('close')

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_dumps_with_root_subvolume_deletes_snapshot():
    config = {'btrfs': {}}
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('get_subvolumes').and_return(
        (module.Subvolume('/', contained_patterns=(Pattern('/etc'),)),),
    )
    flexmock(module).should_receive('make_snapshot_base_path').with_args(
        '/', already_exists=True
    ).and_return(
        (
            module.Opened_directory('/proc/self/fd/4', 4),
            module.Opened_directory('/proc/self/fd/3', 3),
        ),
    )
    flexmock(module.os.path).should_receive('isdir').with_args('/proc/self/fd/4/root').and_return(
        True
    )
    flexmock(module).should_receive('delete_snapshot').with_args(
        'btrfs', '/proc/self/fd/4/root'
    ).once()
    flexmock(module.os).should_receive('rmdir').with_args(
        '.borgmatic-snapshot',
        dir_fd=3,
    ).once()
    flexmock(module.os).should_receive('close')

    module.remove_data_source_dumps(
        hook_config=config['btrfs'],
        config=config,
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )
