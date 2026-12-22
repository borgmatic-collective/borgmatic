import sys

import pytest
from flexmock import flexmock

from borgmatic.hooks.data_source import bootstrap as module


def test_resolve_config_path_symlinks_passes_through_non_symlink():
    flexmock(module.os.path).should_receive('islink').and_return(False)

    assert tuple(module.resolve_config_path_symlinks('test.yaml')) == ('test.yaml',)


def test_resolve_config_path_symlinks_follows_each_symlink():
    flexmock(module.os.path).should_receive('islink').with_args('test.yaml').and_return(True)
    flexmock(module.os.path).should_receive('islink').with_args('dest1.yaml').and_return(True)
    flexmock(module.os.path).should_receive('islink').with_args('dest2.yaml').and_return(False)
    flexmock(module.os).should_receive('readlink').with_args('test.yaml').and_return('dest1.yaml')
    flexmock(module.os).should_receive('readlink').with_args('dest1.yaml').and_return('dest2.yaml')
    flexmock(module.os).should_receive('readlink').with_args('dest2.yaml').never()

    assert tuple(module.resolve_config_path_symlinks('test.yaml')) == (
        'test.yaml',
        'dest1.yaml',
        'dest2.yaml',
    )


def test_resolve_config_path_symlinks_follows_each_relative_symlink():
    flexmock(module.os.path).should_receive('islink').with_args('foo/bar/test.yaml').and_return(
        True
    )
    flexmock(module.os.path).should_receive('islink').with_args('foo/dest1.yaml').and_return(True)
    flexmock(module.os.path).should_receive('islink').with_args('dest2.yaml').and_return(False)
    flexmock(module.os).should_receive('readlink').with_args('foo/bar/test.yaml').and_return(
        '../dest1.yaml'
    )
    flexmock(module.os).should_receive('readlink').with_args('foo/dest1.yaml').and_return(
        '../dest2.yaml'
    )
    flexmock(module.os).should_receive('readlink').with_args('dest2.yaml').never()

    assert tuple(module.resolve_config_path_symlinks('foo/bar/test.yaml')) == (
        'foo/bar/test.yaml',
        'foo/dest1.yaml',
        'dest2.yaml',
    )


def test_resolve_config_path_symlinks_with_too_many_symlinks_raises():
    flexmock(module).MAXIMUM_CONFIG_SYMLINKS_TO_FOLLOW = 2
    flexmock(module.os.path).should_receive('islink').with_args('test.yaml').and_return(True)
    flexmock(module.os.path).should_receive('islink').with_args('dest1.yaml').and_return(True)
    flexmock(module.os.path).should_receive('islink').with_args('dest2.yaml').and_return(True)
    flexmock(module.os.path).should_receive('islink').with_args('dest3.yaml').never()
    flexmock(module.os).should_receive('readlink').with_args('test.yaml').and_return('dest1.yaml')
    flexmock(module.os).should_receive('readlink').with_args('dest1.yaml').and_return('dest2.yaml')
    flexmock(module.os).should_receive('readlink').with_args('dest2.yaml').and_return('dest3.yaml')
    flexmock(module.os).should_receive('readlink').with_args('dest3.yaml').never()

    with pytest.raises(ValueError):
        assert tuple(module.resolve_config_path_symlinks('test.yaml'))


def test_copy_ownership_does_not_raise():
    flexmock(module.os).should_receive('stat').and_return(flexmock(st_uid=5, st_gid=6))
    flexmock(module.os).should_receive('chown')

    module.copy_ownership('/foo', '/bar')


def test_copy_ownership_with_stat_error_does_not_raise():
    flexmock(module.os).should_receive('stat').and_raise(OSError)
    flexmock(module.os).should_receive('chown').never()

    module.copy_ownership('/foo', '/bar')


def test_copy_ownership_with_chown_error_does_not_raise():
    flexmock(module.os).should_receive('stat').and_return(flexmock(st_uid=5, st_gid=6))
    flexmock(module.os).should_receive('chown').and_raise(OSError)

    module.copy_ownership('/foo', '/bar')


def test_copy_configuration_files_copies_each_configuration_file_and_parent_directory():
    flexmock(module.os).should_receive('makedirs').with_args(
        '/run/borgmatic/bootstrap',
        exist_ok=True,
    ).never()
    flexmock(module.shutil).should_receive('copystat').with_args(
        '/',
        '/run/borgmatic/bootstrap',
    ).never()
    flexmock(module.shutil).should_receive('copymode').never()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/', '/run/borgmatic/bootstrap'
    ).never()
    flexmock(module.os).should_receive('makedirs').with_args(
        '/run/borgmatic/bootstrap/etc',
        exist_ok=True,
    ).twice()
    flexmock(module.shutil).should_receive('copystat').with_args(
        '/etc',
        '/run/borgmatic/bootstrap/etc',
    ).twice()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/etc', '/run/borgmatic/bootstrap/etc'
    ).twice()
    flexmock(module.os).should_receive('makedirs').with_args(
        '/run/borgmatic/bootstrap/etc/borgmatic',
        exist_ok=True,
    ).once()
    flexmock(module.shutil).should_receive('copystat').with_args(
        '/etc/borgmatic',
        '/run/borgmatic/bootstrap/etc/borgmatic',
    ).once()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/etc/borgmatic', '/run/borgmatic/bootstrap/etc/borgmatic'
    ).once()
    flexmock(module.os).should_receive('makedirs').with_args(
        '/run/borgmatic/bootstrap/etc/borgmatic.d',
        exist_ok=True,
    ).once()
    flexmock(module.shutil).should_receive('copystat').with_args(
        '/etc/borgmatic.d',
        '/run/borgmatic/bootstrap/etc/borgmatic.d',
    ).once()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/etc/borgmatic.d', '/run/borgmatic/bootstrap/etc/borgmatic.d'
    ).once()
    flexmock(module.shutil).should_receive('copy2').with_args(
        '/etc/borgmatic/config.yaml',
        '/run/borgmatic/bootstrap/etc/borgmatic/config.yaml',
        follow_symlinks=False,
    ).once()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/etc/borgmatic/config.yaml', '/run/borgmatic/bootstrap/etc/borgmatic/config.yaml'
    ).once()
    flexmock(module.shutil).should_receive('copy2').with_args(
        '/etc/borgmatic.d/other.yaml',
        '/run/borgmatic/bootstrap/etc/borgmatic.d/other.yaml',
        follow_symlinks=False,
    ).once()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/etc/borgmatic.d/other.yaml', '/run/borgmatic/bootstrap/etc/borgmatic.d/other.yaml'
    ).once()

    module.copy_configuration_files(
        ('/etc/borgmatic/config.yaml', '/etc/borgmatic.d/other.yaml'),
        '/run/borgmatic/bootstrap',
    )


def test_copy_configuration_files_with_copystat_error_falls_back_to_copymode():
    flexmock(module.os).should_receive('makedirs').with_args(
        '/run/borgmatic/bootstrap',
        exist_ok=True,
    ).never()
    flexmock(module.shutil).should_receive('copystat').with_args(
        '/',
        '/run/borgmatic/bootstrap',
    ).never()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/', '/run/borgmatic/bootstrap'
    ).never()
    flexmock(module.os).should_receive('makedirs').with_args(
        '/run/borgmatic/bootstrap/etc',
        exist_ok=True,
    ).once()
    flexmock(module.shutil).should_receive('copystat').with_args(
        '/etc',
        '/run/borgmatic/bootstrap/etc',
    ).once()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/etc', '/run/borgmatic/bootstrap/etc'
    ).once()
    flexmock(module.os).should_receive('makedirs').with_args(
        '/run/borgmatic/bootstrap/etc/borgmatic',
        exist_ok=True,
    ).once()
    flexmock(module.shutil).should_receive('copystat').with_args(
        '/etc/borgmatic',
        '/run/borgmatic/bootstrap/etc/borgmatic',
    ).and_raise(PermissionError)
    flexmock(module.shutil).should_receive('copymode').with_args(
        '/etc/borgmatic',
        '/run/borgmatic/bootstrap/etc/borgmatic',
    ).once()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/etc/borgmatic', '/run/borgmatic/bootstrap/etc/borgmatic'
    ).once()
    flexmock(module.shutil).should_receive('copy2').with_args(
        '/etc/borgmatic/config.yaml',
        '/run/borgmatic/bootstrap/etc/borgmatic/config.yaml',
        follow_symlinks=False,
    ).once()
    flexmock(module).should_receive('copy_ownership').with_args(
        '/etc/borgmatic/config.yaml', '/run/borgmatic/bootstrap/etc/borgmatic/config.yaml'
    ).once()

    module.copy_configuration_files(
        ('/etc/borgmatic/config.yaml',),
        '/run/borgmatic/bootstrap',
    )


def test_copy_configuration_files_with_config_filename_colliding_with_manifest_raises():
    flexmock(module.os).should_receive('makedirs').never()
    flexmock(module.shutil).should_receive('copystat').never()
    flexmock(module.shutil).should_receive('copymode').never()
    flexmock(module).should_receive('copy_ownership').never()
    flexmock(module.shutil).should_receive('copy2').never()

    with pytest.raises(ValueError):
        module.copy_configuration_files(
            ('/etc/borgmatic/manifest.json',),
            '/run/borgmatic/bootstrap',
        )


def test_dump_data_sources_creates_manifest_file():
    flexmock(module).should_receive('resolve_config_path_symlinks').and_yield(
        'test.yaml', 'linkdest.yaml'
    )
    flexmock(module.os).should_receive('makedirs')
    flexmock(module.importlib.metadata).should_receive('version').and_return('1.0.0')
    manifest_file = flexmock(
        __enter__=lambda *args: flexmock(write=lambda *args: None, close=lambda *args: None),
        __exit__=lambda *args: None,
    )
    flexmock(sys.modules['builtins']).should_receive('open').with_args(
        '/run/borgmatic/bootstrap/manifest.json',
        'w',
        encoding='utf-8',
    ).and_return(manifest_file)
    flexmock(module.json).should_receive('dump').with_args(
        {'borgmatic_version': '1.0.0', 'config_paths': ('test.yaml', 'linkdest.yaml')},
        manifest_file,
    ).once()
    flexmock(module).should_receive('copy_configuration_files').with_args(
        ('test.yaml', 'linkdest.yaml'), '/run/borgmatic/bootstrap'
    )
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').with_args(
        object,
        module.borgmatic.borg.pattern.Pattern(
            '/run/borgmatic/bootstrap', source=module.borgmatic.borg.pattern.Pattern_source.HOOK
        ),
    ).once()

    module.dump_data_sources(
        hook_config=None,
        config={},
        config_paths=('test.yaml',),
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=[],
        dry_run=False,
    )


def test_dump_data_sources_with_store_config_files_false_does_not_create_manifest_file():
    flexmock(module).should_receive('resolve_config_path_symlinks').and_yield('test.yaml')
    flexmock(module.os).should_receive('makedirs').never()
    flexmock(module.json).should_receive('dump').never()
    flexmock(module).should_receive('copy_configuration_files').never()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').never()
    hook_config = {'store_config_files': False}

    module.dump_data_sources(
        hook_config=hook_config,
        config={'bootstrap': hook_config},
        config_paths=('test.yaml',),
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=[],
        dry_run=True,
    )


def test_dump_data_sources_with_dry_run_does_not_create_manifest_file():
    flexmock(module).should_receive('resolve_config_path_symlinks').and_yield('test.yaml')
    flexmock(module.os).should_receive('makedirs').never()
    flexmock(module.json).should_receive('dump').never()
    flexmock(module).should_receive('copy_configuration_files').never()
    flexmock(module.borgmatic.hooks.data_source.config).should_receive('inject_pattern').never()
    module.dump_data_sources(
        hook_config=None,
        config={},
        config_paths=('test.yaml',),
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=[],
        dry_run=True,
    )


def test_remove_data_source_dumps_deletes_manifest_and_parent_directory():
    flexmock(module.borgmatic.config.paths).should_receive(
        'replace_temporary_subdirectory_with_glob',
    ).and_return('/run/borgmatic')
    flexmock(module.glob).should_receive('glob').replace_with(lambda path: [path])
    flexmock(module.shutil).should_receive('rmtree').with_args('/run/borgmatic/bootstrap').once()

    module.remove_data_source_dumps(
        hook_config=None,
        config={},
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )


def test_remove_data_source_dumps_with_dry_run_bails():
    flexmock(module.borgmatic.config.paths).should_receive(
        'replace_temporary_subdirectory_with_glob',
    ).and_return('/run/borgmatic')
    flexmock(module.glob).should_receive('glob').replace_with(lambda path: [path])
    flexmock(module.shutil).should_receive('rmtree').never()

    module.remove_data_source_dumps(
        hook_config=None,
        config={},
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=True,
    )


def test_remove_data_source_dumps_swallows_bootstrap_directory_not_found_error():
    flexmock(module.borgmatic.config.paths).should_receive(
        'replace_temporary_subdirectory_with_glob',
    ).and_return('/run/borgmatic')
    flexmock(module.glob).should_receive('glob').replace_with(lambda path: [path])
    flexmock(module.shutil).should_receive('rmtree').with_args(
        '/run/borgmatic/bootstrap'
    ).and_raise(
        FileNotFoundError,
    ).once()

    module.remove_data_source_dumps(
        hook_config=None,
        config={},
        borgmatic_runtime_directory='/run/borgmatic',
        patterns=flexmock(),
        dry_run=False,
    )
