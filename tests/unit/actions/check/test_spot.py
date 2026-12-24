import sys

import pytest
from flexmock import flexmock

from borgmatic.actions.check import spot as module


@pytest.mark.parametrize(
    'status_mode,expected_result',
    (
        (module.stat.S_IFDIR | 0o755, False),
        (module.stat.S_IFLNK | 0o644, True),
        (module.stat.S_IFREG | 0o644, True),
        (module.stat.S_IFIFO | 0o644, False),
        (module.stat.S_IFBLK | 0o644, True),
        (module.stat.S_IFCHR | 0o644, True),
        (module.stat.S_IFSOCK | 0o644, False),
    ),
    ids=('directory', 'symlink', 'regular', 'fifo', 'block_device', 'character_device', 'socket'),
)
def test_borg_parity_source_path_only_includes_parity_file_types(status_mode, expected_result):
    flexmock(module.os).should_receive('lstat').with_args('/path').and_return(
        flexmock(st_mode=status_mode)
    )

    assert module.borg_parity_source_path('/path') is expected_result


def test_borg_parity_source_path_does_not_include_missing_file():
    flexmock(module.os).should_receive('lstat').with_args('/path').and_raise(OSError)

    assert module.borg_parity_source_path('/path') is False


def test_collect_spot_check_source_paths_parses_borg_output_and_includes_bootstrap_config_paths():
    flexmock(module.borgmatic.hooks.dispatch).should_receive('call_hooks').and_return(
        {'hook1': False, 'hook2': True},
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.borg.create).should_receive('make_base_create_command').with_args(
        dry_run=True,
        repository_path='repo',
        config=object,
        patterns=object,
        local_borg_version=object,
        global_arguments=object,
        borgmatic_runtime_directory='/run/borgmatic',
        local_path=object,
        remote_path=object,
        stream_processes=True,
    ).and_return((('borg', 'create'), ('repo::archive',), flexmock()))
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    flexmock(module.borgmatic.borg.environment).should_receive('make_environment').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield(
        'warning: stuff',
        '- /etc/path',
        'x /etc/excluded',
        '+ /etc/other',
        '? /nope',
    )
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module).should_receive('borg_parity_source_path').and_return(True)

    assert module.collect_spot_check_source_paths(
        repository={'path': 'repo'},
        config={'working_directory': '/'},
        patterns=flexmock(),
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/borgmatic',
    ) == ('/etc/path',)


def test_collect_spot_check_source_paths_with_feature_available_parses_borg_output_assuming_borg_2_path_prefix():
    flexmock(module.borgmatic.hooks.dispatch).should_receive('call_hooks').and_return(
        {'hook1': False, 'hook2': True},
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.borg.create).should_receive('make_base_create_command').with_args(
        dry_run=True,
        repository_path='repo',
        config=object,
        patterns=object,
        local_borg_version=object,
        global_arguments=object,
        borgmatic_runtime_directory='/run/borgmatic',
        local_path=object,
        remote_path=object,
        stream_processes=True,
    ).and_return((('borg', 'create'), ('repo::archive',), flexmock()))
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    flexmock(module.borgmatic.borg.environment).should_receive('make_environment').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield(
        'warning: stuff',
        '- /etc/path',
        'x /etc/excluded',
        '+ /etc/other',
        '? /nope',
    )
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module).should_receive('borg_parity_source_path').and_return(True)

    assert module.collect_spot_check_source_paths(
        repository={'path': 'repo'},
        config={'working_directory': '/'},
        patterns=flexmock(),
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/borgmatic',
    ) == ('/etc/other',)


def test_collect_spot_check_source_paths_with_non_borg_parity_paths_omits_them():
    flexmock(module.borgmatic.hooks.dispatch).should_receive('call_hooks').and_return(
        {'hook1': False, 'hook2': True},
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.borg.create).should_receive('make_base_create_command').with_args(
        dry_run=True,
        repository_path='repo',
        config=object,
        patterns=object,
        local_borg_version=object,
        global_arguments=object,
        borgmatic_runtime_directory='/run/borgmatic',
        local_path=object,
        remote_path=object,
        stream_processes=True,
    ).and_return((('borg', 'create'), ('repo::archive',), flexmock()))
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    flexmock(module.borgmatic.borg.environment).should_receive('make_environment').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield(
        'warning: stuff',
        '- /etc/path',
        '- /etc/other',
        '? /nope',
    )
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module).should_receive('borg_parity_source_path').with_args('/etc/path').and_return(
        True
    )
    flexmock(module).should_receive('borg_parity_source_path').with_args('/etc/other').and_return(
        False
    )

    assert module.collect_spot_check_source_paths(
        repository={'path': 'repo'},
        config={'working_directory': '/'},
        patterns=flexmock(),
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/borgmatic',
    ) == ('/etc/path',)


def test_collect_spot_check_source_paths_omits_progress_from_create_dry_run_command():
    flexmock(module.borgmatic.hooks.dispatch).should_receive('call_hooks').and_return(
        {'hook1': False, 'hook2': False},
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.borg.create).should_receive('make_base_create_command').with_args(
        dry_run=True,
        repository_path='repo',
        config={'working_directory': '/', 'progress': False, 'list_details': True},
        patterns=object,
        local_borg_version=object,
        global_arguments=object,
        borgmatic_runtime_directory='/run/borgmatic',
        local_path=object,
        remote_path=object,
        stream_processes=False,
    ).and_return((('borg', 'create'), ('repo::archive',), flexmock()))
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    flexmock(module.borgmatic.borg.environment).should_receive('make_environment').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield(
        'warning: stuff',
        '- /etc/path',
        '- /etc/other',
        '? /nope',
    )
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module).should_receive('borg_parity_source_path').and_return(True)

    assert module.collect_spot_check_source_paths(
        repository={'path': 'repo'},
        config={'working_directory': '/', 'progress': True},
        patterns=flexmock(),
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/borgmatic',
    ) == ('/etc/path', '/etc/other')


def test_collect_spot_check_source_paths_passes_through_stream_processes_false():
    flexmock(module.borgmatic.hooks.dispatch).should_receive('call_hooks').and_return(
        {'hook1': False, 'hook2': False},
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.borg.create).should_receive('make_base_create_command').with_args(
        dry_run=True,
        repository_path='repo',
        config=object,
        patterns=object,
        local_borg_version=object,
        global_arguments=object,
        borgmatic_runtime_directory='/run/borgmatic',
        local_path=object,
        remote_path=object,
        stream_processes=False,
    ).and_return((('borg', 'create'), ('repo::archive',), flexmock()))
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    flexmock(module.borgmatic.borg.environment).should_receive('make_environment').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield(
        'warning: stuff',
        '- /etc/path',
        '- /etc/other',
        '? /nope',
    )
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module).should_receive('borg_parity_source_path').and_return(True)

    assert module.collect_spot_check_source_paths(
        repository={'path': 'repo'},
        config={'working_directory': '/'},
        patterns=flexmock(),
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/borgmatic',
    ) == ('/etc/path', '/etc/other')


def test_collect_spot_check_source_paths_without_working_directory_parses_borg_output():
    flexmock(module.borgmatic.hooks.dispatch).should_receive('call_hooks').and_return(
        {'hook1': False, 'hook2': True},
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.borg.create).should_receive('make_base_create_command').with_args(
        dry_run=True,
        repository_path='repo',
        config=object,
        patterns=object,
        local_borg_version=object,
        global_arguments=object,
        borgmatic_runtime_directory='/run/borgmatic',
        local_path=object,
        remote_path=object,
        stream_processes=True,
    ).and_return((('borg', 'create'), ('repo::archive',), flexmock()))
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    flexmock(module.borgmatic.borg.environment).should_receive('make_environment').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield(
        'warning: stuff',
        '- /etc/path',
        '- /etc/other',
        '? /nope',
    )
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module).should_receive('borg_parity_source_path').and_return(True)

    assert module.collect_spot_check_source_paths(
        repository={'path': 'repo'},
        config={},
        patterns=flexmock(),
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/borgmatic',
    ) == ('/etc/path', '/etc/other')


def test_collect_spot_check_archive_paths_excludes_directories_and_pipes():
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/home/user/.borgmatic')
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'type': 'f', 'path': 'etc/path'},
        {'type': 'p', 'path': 'var/pipe'},
        {'type': 'f', 'path': 'etc/other'},
        {'type': 'd', 'path': 'etc/dir'},
    )

    assert module.collect_spot_check_archive_paths(
        repository={'path': 'repo'},
        archive='archive',
        config={},
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/user/1001/borgmatic',
    ) == {'etc/path', 'etc/other'}


def test_collect_spot_check_archive_paths_excludes_file_in_borgmatic_runtime_directory_as_stored_with_prefix_truncation():
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/root/.borgmatic')
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'type': 'f', 'path': 'etc/path'},
        {'type': 'f', 'path': 'borgmatic/some/thing'},
    )

    assert module.collect_spot_check_archive_paths(
        repository={'path': 'repo'},
        archive='archive',
        config={},
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/user/0/borgmatic',
    ) == {'etc/path'}


def test_collect_spot_check_archive_paths_excludes_file_in_borgmatic_source_directory():
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/root/.borgmatic')
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'type': 'f', 'path': 'etc/path'},
        {'type': 'f', 'path': 'root/.borgmatic/some/thing'},
    )

    assert module.collect_spot_check_archive_paths(
        repository={'path': 'repo'},
        archive='archive',
        config={},
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/user/0/borgmatic',
    ) == {'etc/path'}


def test_collect_spot_check_archive_paths_excludes_file_in_borgmatic_runtime_directory():
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/root.borgmatic')
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'type': 'f', 'path': 'etc/path'},
        {'type': 'f', 'path': 'run/user/0/borgmatic/some/thing'},
    )

    assert module.collect_spot_check_archive_paths(
        repository={'path': 'repo'},
        archive='archive',
        config={},
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/user/0/borgmatic',
    ) == {'etc/path'}


def test_collect_spot_check_source_paths_uses_working_directory():
    flexmock(module.borgmatic.hooks.dispatch).should_receive('call_hooks').and_return(
        {'hook1': False, 'hook2': True},
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.borg.create).should_receive('make_base_create_command').with_args(
        dry_run=True,
        repository_path='repo',
        config={'working_directory': '/working/dir', 'progress': False, 'list_details': True},
        patterns=object,
        local_borg_version=object,
        global_arguments=object,
        borgmatic_runtime_directory='/run/borgmatic',
        local_path=object,
        remote_path=object,
        stream_processes=True,
    ).and_return((('borg', 'create'), ('repo::archive',), flexmock()))
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    flexmock(module.borgmatic.borg.environment).should_receive('make_environment').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        '/working/dir',
    )
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield(
        'warning: stuff',
        '- foo',
        '- bar',
        '? /nope',
    )
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module).should_receive('borg_parity_source_path').with_args(
        '/working/dir/foo'
    ).and_return(True)
    flexmock(module).should_receive('borg_parity_source_path').with_args(
        '/working/dir/bar'
    ).and_return(True)

    assert module.collect_spot_check_source_paths(
        repository={'path': 'repo'},
        config={'working_directory': '/working/dir'},
        patterns=flexmock(),
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/borgmatic',
    ) == ('foo', 'bar')


def test_collect_spot_check_source_paths_deduplicates_borg_output_paths():
    flexmock(module.borgmatic.hooks.dispatch).should_receive('call_hooks').and_return(
        {'hook1': False, 'hook2': True},
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.borg.create).should_receive('make_base_create_command').with_args(
        dry_run=True,
        repository_path='repo',
        config=object,
        patterns=object,
        local_borg_version=object,
        global_arguments=object,
        borgmatic_runtime_directory='/run/borgmatic',
        local_path=object,
        remote_path=object,
        stream_processes=True,
    ).and_return((('borg', 'create'), ('repo::archive',), flexmock()))
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    flexmock(module.borgmatic.borg.environment).should_receive('make_environment').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.execute).should_receive(
        'execute_command_and_capture_output',
    ).and_yield(
        'warning: stuff',
        '- /etc/path',
        '- /etc/other',
        '? /nope',
        '- /etc/path',
    )
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module).should_receive('borg_parity_source_path').and_return(True)

    assert module.collect_spot_check_source_paths(
        repository={'path': 'repo'},
        config={'working_directory': '/'},
        patterns=flexmock(),
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/borgmatic',
    ) == ('/etc/path', '/etc/other')


@pytest.mark.parametrize(
    'status_mode,expected_result',
    (
        (module.stat.S_IFDIR | 0o755, False),
        (module.stat.S_IFLNK | 0o644, False),
        (module.stat.S_IFREG | 0o644, True),
        (module.stat.S_IFIFO | 0o644, False),
        (module.stat.S_IFBLK | 0o644, False),
        (module.stat.S_IFCHR | 0o644, False),
        (module.stat.S_IFSOCK | 0o644, False),
    ),
    ids=('directory', 'symlink', 'regular', 'fifo', 'block_device', 'character_device', 'socket'),
)
def test_hashable_source_path_only_includes_regular_file_type(status_mode, expected_result):
    flexmock(module.os).should_receive('lstat').with_args('/path').and_return(
        flexmock(st_mode=status_mode)
    )

    assert module.hashable_source_path('/path') is expected_result


def test_hashable_source_path_does_not_include_missing_file():
    flexmock(module.os).should_receive('lstat').with_args('/path').and_raise(OSError)

    assert module.hashable_source_path('/path') is False


def test_compare_spot_check_hashes_returns_paths_having_failing_hashes():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    builtins.should_receive('open').with_args('/bar', 'rb').and_return(bar_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''},
        {},
        {'blake2b': 'nothash2', 'path': 'bar', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'archives',
                    'frequency': '2 weeks',
                },
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/foo', '/bar', '/baz', '/quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('/bar',)


def test_compare_spot_check_hashes_with_hash_algorithm_hashes_with_it():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(foo_file, 'sha256').and_return(
        flexmock(hexdigest=lambda: 'hash1')
    )
    builtins.should_receive('open').with_args('/bar', 'rb').and_return(bar_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(bar_file, 'sha256').and_return(
        flexmock(hexdigest=lambda: 'hash2')
    )
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'sha256': 'hash1', 'path': 'foo', 'linktarget': ''},
        {},
        {'sha256': 'nothash2', 'path': 'bar', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'archives',
                    'frequency': '2 weeks',
                },
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                    'hash_algorithm': 'sha256',
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/foo', '/bar', '/baz', '/quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('/bar',)


def test_compare_spot_check_hashes_treats_hash_error_as_empty_hash():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(foo_file, 'blake2b').and_raise(
        PermissionError
    )
    builtins.should_receive('open').with_args('/bar', 'rb').and_return(bar_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''},
        {},
        {'blake2b': 'hash2', 'path': 'bar', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'archives',
                    'frequency': '2 weeks',
                },
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/foo', '/bar', '/baz', '/quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('/foo',)


def test_compare_spot_check_hashes_returns_relative_paths_having_failing_hashes():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    builtins.should_receive('open').with_args('bar', 'rb').and_return(bar_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''},
        {'blake2b': 'nothash2', 'path': 'bar', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'archives',
                    'frequency': '2 weeks',
                },
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('foo', 'bar', 'baz', 'quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('bar',)


def test_compare_spot_check_hashes_handles_data_sample_percentage_above_100():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    builtins.should_receive('open').with_args('/bar', 'rb').and_return(bar_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'nothash1', 'path': 'foo', 'linktarget': ''},
        {'blake2b': 'nothash2', 'path': 'bar', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'archives',
                    'frequency': '2 weeks',
                },
                {
                    'name': 'spot',
                    'data_sample_percentage': 1000,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/foo', '/bar'),
        archive_paths={'foo', 'bar'},
        source_to_archive_root_paths=(('/foo', 'foo'), ('/bar', 'bar')),
    ) == ('/foo', '/bar')


def test_compare_spot_check_hashes_considers_path_missing_from_archive_as_not_matching():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    builtins.should_receive('open').with_args('/bar', 'rb').and_return(bar_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''}
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/foo', '/bar', '/baz', '/quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('/bar',)


def test_compare_spot_check_hashes_skips_hard_link_path_in_archive():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    builtins.should_receive('open').with_args('/bar', 'rb').and_return(bar_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    builtins.should_receive('open').with_args('/hard/./link', 'rb').and_return(
        hard_link_file := flexmock()
    )
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        hard_link_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.split('/./')[-1].lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''},
        {'blake2b': 'hash2', 'path': 'bar', 'linktarget': ''},
        {'blake2b': '', 'path': 'link', 'linktarget': 'foo'},
    )

    assert (
        module.compare_spot_check_hashes(
            repository={'path': 'repo'},
            archive='archive',
            config={
                'checks': [
                    {
                        'name': 'spot',
                        'data_sample_percentage': 100,
                    },
                ],
            },
            local_borg_version=flexmock(),
            global_arguments=flexmock(),
            local_path=flexmock(),
            remote_path=flexmock(),
            source_paths=('/foo', '/bar', '/hard/./link'),
            archive_paths={'foo', 'bar', 'link'},
            source_to_archive_root_paths=(('/foo', 'foo'), ('/bar', 'bar'), ('/hard/link', 'link')),
        )
        == ()
    )


def test_compare_spot_check_hashes_with_feature_available_does_not_skip_hard_link_path_in_archive():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    builtins.should_receive('open').with_args('/bar', 'rb').and_return(bar_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    builtins.should_receive('open').with_args('/hard/./link', 'rb').and_return(
        hard_link_file := flexmock()
    )
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        hard_link_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.split('/./')[-1].lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo'},
        {'blake2b': 'hash2', 'path': 'bar'},
        {'blake2b': 'hash1', 'path': 'link'},
    )

    assert (
        module.compare_spot_check_hashes(
            repository={'path': 'repo'},
            archive='archive',
            config={
                'checks': [
                    {
                        'name': 'spot',
                        'data_sample_percentage': 100,
                    },
                ],
            },
            local_borg_version=flexmock(),
            global_arguments=flexmock(),
            local_path=flexmock(),
            remote_path=flexmock(),
            source_paths=('/foo', '/bar', '/hard/./link'),
            archive_paths={'foo', 'bar', 'link'},
            source_to_archive_root_paths=(('/foo', 'foo'), ('/bar', 'bar'), ('/hard/link', 'link')),
        )
        == ()
    )


def test_compare_spot_check_hashes_considers_symlink_path_as_not_matching():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').with_args('/foo').and_return(True)
    flexmock(module).should_receive('hashable_source_path').with_args('/bar').and_return(False)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''},
        {'blake2b': 'hash2', 'path': 'bar', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/foo', '/bar', '/baz', '/quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('/bar',)


def test_compare_spot_check_hashes_considers_borg_2_symlink_path_as_not_matching():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').with_args('/foo').and_return(True)
    flexmock(module).should_receive('hashable_source_path').with_args('/bar').and_return(False)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'target': ''},
        {'blake2b': 'hash2', 'path': 'bar', 'target': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/foo', '/bar', '/baz', '/quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('/bar',)


def test_compare_spot_check_hashes_considers_non_existent_path_as_not_matching():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').with_args('/foo').and_return(True)
    flexmock(module).should_receive('hashable_source_path').with_args('/bar').and_return(False)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''},
        {'blake2b': 'hash2', 'path': 'bar', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/foo', '/bar', '/baz', '/quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('/bar',)


def test_compare_spot_check_hashes_with_too_many_paths_processes_them_in_chunks():
    flexmock(module).SAMPLE_PATHS_SUBSET_COUNT = 2
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/foo', 'rb').and_return(foo_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    builtins.should_receive('open').with_args('/bar', 'rb').and_return(bar_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    builtins.should_receive('open').with_args('/baz', 'rb').and_return(baz_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        baz_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash3'))
    builtins.should_receive('open').with_args('/quux', 'rb').and_return(quux_file := flexmock())
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        quux_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash4'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''},
        {'blake2b': 'hash2', 'path': 'bar', 'linktarget': ''},
    ).and_yield(
        {'blake2b': 'hash3', 'path': 'baz', 'linktarget': ''},
        {'blake2b': 'nothash4', 'path': 'quux', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'archives',
                    'frequency': '2 weeks',
                },
                {
                    'name': 'spot',
                    'data_sample_percentage': 100,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/foo', '/bar', '/baz', '/quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('/quux',)


def test_compare_spot_check_hashes_uses_working_directory_to_access_source_paths():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        '/working/dir',
    )
    flexmock(module).should_receive('hashable_source_path').with_args(
        '/working/dir/foo'
    ).and_return(True)
    flexmock(module).should_receive('hashable_source_path').with_args(
        '/working/dir/bar'
    ).and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/working/dir/foo', 'rb').and_return(
        foo_file := flexmock()
    )
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    builtins.should_receive('open').with_args('/working/dir/bar', 'rb').and_return(
        bar_file := flexmock()
    )
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path)
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''},
        {'blake2b': 'nothash2', 'path': 'bar', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'archives',
                    'frequency': '2 weeks',
                },
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                },
            ],
            'working_directory': '/working/dir',
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('foo', 'bar', 'baz', 'quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('foo', 'foo'),
            ('bar', 'bar'),
            ('baz', 'baz'),
            ('quux', 'quux'),
        ),
    ) == ('bar',)


def test_compare_spot_check_hashes_with_slashdot_hack_returns_paths_having_failing_hashes():
    flexmock(module.random).should_receive('SystemRandom').and_return(
        flexmock(sample=lambda population, count: population[:count]),
    )
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(
        None,
    )
    flexmock(module).should_receive('hashable_source_path').and_return(True)
    builtins = flexmock(sys.modules['builtins'])
    builtins.should_receive('open').with_args('/base/./foo', 'rb').and_return(
        foo_file := flexmock()
    )
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        foo_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash1'))
    builtins.should_receive('open').with_args('/base/./bar', 'rb').and_return(
        bar_file := flexmock()
    )
    flexmock(module.hashlib).should_receive('file_digest').with_args(
        bar_file, 'blake2b'
    ).and_return(flexmock(hexdigest=lambda: 'hash2'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.split('/./')[-1].lstrip('/'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.list).should_receive('capture_archive_listing').and_yield(
        {'blake2b': 'hash1', 'path': 'foo', 'linktarget': ''},
        {},
        {'blake2b': 'nothash2', 'path': 'bar', 'linktarget': ''},
    )

    assert module.compare_spot_check_hashes(
        repository={'path': 'repo'},
        archive='archive',
        config={
            'checks': [
                {
                    'name': 'archives',
                    'frequency': '2 weeks',
                },
                {
                    'name': 'spot',
                    'data_sample_percentage': 50,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        source_paths=('/base/./foo', '/base/./bar', '/other/./baz', '/other/./quux'),
        archive_paths={'foo', 'bar', 'baz', 'quux'},
        source_to_archive_root_paths=(
            ('/foo', 'foo'),
            ('/bar', 'bar'),
            ('/baz', 'baz'),
            ('/quux', 'quux'),
        ),
    ) == ('/base/./bar',)


def test_spot_check_without_spot_configuration_errors():
    with pytest.raises(ValueError):
        module.spot_check(
            repository={'path': 'repo'},
            config={
                'checks': [
                    {
                        'name': 'archives',
                    },
                ],
            },
            local_borg_version=flexmock(),
            global_arguments=flexmock(),
            local_path=flexmock(),
            remote_path=flexmock(),
            borgmatic_runtime_directory='/run/borgmatic',
        )


def test_spot_check_without_any_configuration_errors():
    with pytest.raises(ValueError):
        module.spot_check(
            repository={'path': 'repo'},
            config={},
            local_borg_version=flexmock(),
            global_arguments=flexmock(),
            local_path=flexmock(),
            remote_path=flexmock(),
            borgmatic_runtime_directory='/run/borgmatic',
        )


def test_spot_check_data_tolerance_percentage_greater_than_data_sample_percentage_errors():
    with pytest.raises(ValueError):
        module.spot_check(
            repository={'path': 'repo'},
            config={
                'checks': [
                    {
                        'name': 'spot',
                        'data_tolerance_percentage': 7,
                        'data_sample_percentage': 5,
                    },
                ],
            },
            local_borg_version=flexmock(),
            global_arguments=flexmock(),
            local_path=flexmock(),
            remote_path=flexmock(),
            borgmatic_runtime_directory='/run/borgmatic',
        )


def test_spot_check_with_count_delta_greater_than_count_tolerance_percentage_errors():
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'collect_and_process_patterns'
    ).and_return(flexmock())
    flexmock(module).should_receive('collect_spot_check_source_paths').and_return(
        ('/foo', '/bar', '/baz', '/quux'),
    )
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').and_return(
        'archive',
    )
    flexmock(module).should_receive('collect_spot_check_archive_paths').and_return(
        ('/foo', '/bar'),
    ).once()
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'make_source_to_archive_root_map'
    ).and_return(flexmock())
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'map_source_path_to_archive_path'
    ).replace_with(lambda source_path, *other: source_path.lstrip('/'))

    with pytest.raises(ValueError) as error:
        module.spot_check(
            repository={'path': 'repo'},
            config={
                'checks': [
                    {
                        'name': 'spot',
                        'count_tolerance_percentage': 1,
                        'data_tolerance_percentage': 4,
                        'data_sample_percentage': 5,
                    },
                ],
            },
            local_borg_version=flexmock(),
            global_arguments=flexmock(),
            local_path=flexmock(),
            remote_path=flexmock(),
            borgmatic_runtime_directory='/run/borgmatic',
        )

    assert (
        str(error.value)
        == 'Spot check failed\n50.00% file count delta between source paths (4 total) and latest archive (2 total); tolerance is 1%\nOnly in source paths: /foo, /bar, /baz, /quux\nOnly in latest archive: /bar, /foo'
    )


def test_spot_check_with_failing_percentage_greater_than_data_tolerance_percentage_errors():
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'collect_and_process_patterns'
    ).and_return(flexmock())
    flexmock(module).should_receive('collect_spot_check_source_paths').and_return(
        ('/foo', '/bar', '/baz', '/quux'),
    )
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').and_return(
        'archive',
    )
    flexmock(module).should_receive('collect_spot_check_archive_paths').and_return(('/foo', '/bar'))
    flexmock(module).should_receive('compare_spot_check_hashes').and_return(
        ('/bar', '/baz', '/quux'),
    ).once()
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'make_source_to_archive_root_map'
    ).and_return(flexmock())

    with pytest.raises(ValueError):
        module.spot_check(
            repository={'path': 'repo'},
            config={
                'checks': [
                    {
                        'name': 'spot',
                        'count_tolerance_percentage': 55,
                        'data_tolerance_percentage': 4,
                        'data_sample_percentage': 5,
                    },
                ],
            },
            local_borg_version=flexmock(),
            global_arguments=flexmock(),
            local_path=flexmock(),
            remote_path=flexmock(),
            borgmatic_runtime_directory='/run/borgmatic',
        )


def test_spot_check_with_high_enough_tolerances_does_not_raise():
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'collect_and_process_patterns'
    ).and_return(flexmock())
    flexmock(module).should_receive('collect_spot_check_source_paths').and_return(
        ('/foo', '/bar', '/baz', '/quux'),
    )
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').and_return(
        'archive',
    )
    flexmock(module).should_receive('collect_spot_check_archive_paths').and_return(('/foo', '/bar'))
    flexmock(module).should_receive('compare_spot_check_hashes').and_return(
        ('/bar', '/baz', '/quux'),
    ).once()
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'make_source_to_archive_root_map'
    ).and_return(flexmock())

    module.spot_check(
        repository={'path': 'repo'},
        config={
            'checks': [
                {
                    'name': 'spot',
                    'count_tolerance_percentage': 55,
                    'data_tolerance_percentage': 80,
                    'data_sample_percentage': 80,
                },
            ],
        },
        local_borg_version=flexmock(),
        global_arguments=flexmock(),
        local_path=flexmock(),
        remote_path=flexmock(),
        borgmatic_runtime_directory='/run/borgmatic',
    )


def test_spot_check_without_any_source_paths_errors():
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'collect_and_process_patterns'
    ).and_return(flexmock())
    flexmock(module).should_receive('collect_spot_check_source_paths').and_return(())
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').and_return(
        'archive',
    )
    flexmock(module).should_receive('collect_spot_check_archive_paths').and_return(('/foo', '/bar'))
    flexmock(module.borgmatic.actions.check.paths).should_receive(
        'make_source_to_archive_root_map'
    ).never()
    flexmock(module).should_receive('compare_spot_check_hashes').never()

    with pytest.raises(ValueError):
        module.spot_check(
            repository={'path': 'repo'},
            config={
                'checks': [
                    {
                        'name': 'spot',
                        'count_tolerance_percentage': 10,
                        'data_tolerance_percentage': 40,
                        'data_sample_percentage': 50,
                    },
                ],
            },
            local_borg_version=flexmock(),
            global_arguments=flexmock(),
            local_path=flexmock(),
            remote_path=flexmock(),
            borgmatic_runtime_directory='/run/borgmatic',
        )
