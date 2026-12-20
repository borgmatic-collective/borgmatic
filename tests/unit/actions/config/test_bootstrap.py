import pytest
from flexmock import flexmock

from borgmatic.actions.config import bootstrap as module


def test_make_bootstrap_config_uses_bootstrap_arguments():
    config = module.make_bootstrap_config(
        flexmock(
            borgmatic_source_directory='/source',
            local_path='borg1',
            remote_path='borg2',
            ssh_command='ssh',
            user_runtime_directory='/run',
        )
    )

    assert config['match_archives'] == '*'
    assert config['borgmatic_source_directory'] == '/source'
    assert config['local_path'] == 'borg1'
    assert config['remote_path'] == 'borg2'
    assert config['relocated_repo_access_is_ok']
    assert config['ssh_command'] == 'ssh'
    assert config['user_runtime_directory'] == '/run'


def test_load_config_paths_from_archive_returns_list_of_config_paths():
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/source')
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module.borgmatic.execute).should_receive('log_outputs').and_return(
        ('{"borgmatic_version": "2.2.4", "config_paths": ["/etc/borgmatic/config.yaml"]}',)
    )
    flexmock(
        module, BORGMATIC_VERSION_INTRODUCING_CONFIG_PATHS_IN_BOOTSTRAP_DIRECTORY=(2, 2, 3, 'dev0')
    )
    flexmock(module.packaging.version).should_receive('parse').and_return((2, 2, 4))
    expected_strip_components_count = len('borgmatic/bootstrap'.split(module.os.path.sep))

    assert module.load_config_paths_from_archive(
        'repo',
        'archive',
        config={},
        local_borg_version=flexmock(),
        global_arguments=flexmock(dry_run=False),
        borgmatic_runtime_directory='/run',
    ) == (('/borgmatic/bootstrap/etc/borgmatic/config.yaml',), expected_strip_components_count)


def test_load_config_paths_from_archive_with_old_borgmatic_version_returns_list_of_unprefixed_config_paths():
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/source')
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module.borgmatic.execute).should_receive('log_outputs').and_return(
        ('{"borgmatic_version": "2.2.4", "config_paths": ["/etc/borgmatic/config.yaml"]}',)
    )
    flexmock(
        module, BORGMATIC_VERSION_INTRODUCING_CONFIG_PATHS_IN_BOOTSTRAP_DIRECTORY=(2, 2, 3, 'dev0')
    )
    flexmock(module.packaging.version).should_receive('parse').and_return((2, 2, 2))

    assert module.load_config_paths_from_archive(
        'repo',
        'archive',
        config={},
        local_borg_version=flexmock(),
        global_arguments=flexmock(dry_run=False),
        borgmatic_runtime_directory='/run',
    ) == (('/etc/borgmatic/config.yaml',), 0)


def test_load_config_paths_from_archive_probes_for_manifest():
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/source')
    flexmock(module.os.path).should_call('join')
    flexmock(module.os.path).should_call('join').with_args(
        '/borgmatic',
        'bootstrap',
        'manifest.json',
    ).once()
    flexmock(module.os.path).should_call('join').with_args(
        '/run',
        'bootstrap',
        'manifest.json',
    ).once()
    flexmock(module.os.path).should_call('join').with_args(
        '/source',
        'bootstrap',
        'manifest.json',
    ).once()
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module.borgmatic.execute).should_receive('log_outputs').and_return(('',)).and_return(
        ('',)
    ).and_return(
        ('{"borgmatic_version": "2.2.4", "config_paths": ["/etc/borgmatic/config.yaml"]}',)
    )
    flexmock(
        module, BORGMATIC_VERSION_INTRODUCING_CONFIG_PATHS_IN_BOOTSTRAP_DIRECTORY=(2, 2, 3, 'dev0')
    )
    flexmock(module.packaging.version).should_receive('parse').and_return((2, 2, 4))
    expected_strip_components_count = len('source/bootstrap'.split(module.os.path.sep))

    assert module.load_config_paths_from_archive(
        'repo',
        'archive',
        config={},
        local_borg_version=flexmock(),
        global_arguments=flexmock(dry_run=False),
        borgmatic_runtime_directory='/run',
    ) == (('/source/bootstrap/etc/borgmatic/config.yaml',), expected_strip_components_count)


def test_load_config_paths_from_archive_with_missing_manifest_raises_value_error():
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/source')
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module.borgmatic.execute).should_receive('log_outputs').and_return(('',))

    with pytest.raises(ValueError):
        module.load_config_paths_from_archive(
            'repo',
            'archive',
            config={},
            local_borg_version=flexmock(),
            global_arguments=flexmock(dry_run=False),
            borgmatic_runtime_directory='/run',
        )


def test_load_config_paths_from_archive_with_broken_json_raises_value_error():
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/source')
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module.borgmatic.execute).should_receive('log_outputs').and_return(
        ('{{"borgmatic_version": "2.2.3", "config_paths": ["/oops}',)
    )
    flexmock(
        module, BORGMATIC_VERSION_INTRODUCING_CONFIG_PATHS_IN_BOOTSTRAP_DIRECTORY=(2, 2, 3, 'dev0')
    )
    flexmock(module.packaging.version).should_receive('parse').and_return((2, 2, 3))

    with pytest.raises(ValueError):
        module.load_config_paths_from_archive(
            'repo',
            'archive',
            config={},
            local_borg_version=flexmock(),
            global_arguments=flexmock(dry_run=False),
            borgmatic_runtime_directory='/run',
        )


def test_load_config_paths_from_archive_with_json_missing_borgmatic_version_key_raises_value_error():
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/source')
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module.borgmatic.execute).should_receive('log_outputs').and_return(
        ('{"config_paths": ["config.yaml"]}',)
    )

    with pytest.raises(ValueError):
        module.load_config_paths_from_archive(
            'repo',
            'archive',
            config={},
            local_borg_version=flexmock(),
            global_arguments=flexmock(dry_run=False),
            borgmatic_runtime_directory='/run',
        )


def test_load_config_paths_from_archive_with_invalid_borgmatic_version_raises_value_error():
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/source')
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module.borgmatic.execute).should_receive('log_outputs').and_return(
        ('{"borgmatic_version": "yes", "config_paths": ["config.yaml"]}',)
    )
    flexmock(module.packaging.version).should_receive('parse').and_raise(
        module.packaging.version.InvalidVersion
    )

    with pytest.raises(ValueError):
        module.load_config_paths_from_archive(
            'repo',
            'archive',
            config={},
            local_borg_version=flexmock(),
            global_arguments=flexmock(dry_run=False),
            borgmatic_runtime_directory='/run',
        )


def test_load_config_paths_from_archive_with_json_missing_config_paths_key_raises_value_error():
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    flexmock(module.borgmatic.config.paths).should_receive(
        'get_borgmatic_source_directory',
    ).and_return('/source')
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.logger).should_receive('Log_prefix').and_return(flexmock())
    flexmock(module.borgmatic.execute).should_receive('log_outputs').and_return(
        ('{"borgmatic_version": "2.3.3"}',)
    )
    flexmock(module.packaging.version).should_receive('parse').and_return((2, 2, 3))

    with pytest.raises(ValueError):
        module.load_config_paths_from_archive(
            'repo',
            'archive',
            config={},
            local_borg_version=flexmock(),
            global_arguments=flexmock(dry_run=False),
            borgmatic_runtime_directory='/run',
        )


def test_run_bootstrap_extracts_config_files():
    flexmock(module).should_receive('make_bootstrap_config').and_return({})
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').and_return(
        'archive',
    )
    flexmock(module.borgmatic.config.paths).should_receive('Runtime_directory').and_return(
        flexmock(),
    )
    flexmock(module).should_receive('load_config_paths_from_archive').and_return(
        (('/borgmatic/bootstrap/config.yaml',), 2),
    )
    bootstrap_arguments = flexmock(
        repository='repo',
        archive='archive',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()
    flexmock(module.borgmatic.config.paths).should_receive('Runtime_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    extract_process = flexmock(
        stdout=flexmock(
            read=lambda: (
                '{"borgmatic_version": "2.2.3", "config_paths": ["borgmatic/config.yaml"]}'
            ),
        ),
    )
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').with_args(
        False,
        'repo',
        'archive',
        ['borgmatic/bootstrap/config.yaml'],
        object,
        local_borg_version,
        global_arguments,
        local_path='borg7',
        remote_path='borg8',
        extract_to_stdout=False,
        destination_path='dest',
        strip_components=3,  # 1 for the user argument + 2 for "/borgmatic/bootstrap"
    ).and_return(
        extract_process,
    ).once()

    module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)


def test_run_bootstrap_with_glob_in_config_path_extracts_it_using_shell_prefix():
    flexmock(module).should_receive('make_bootstrap_config').and_return({})
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').and_return(
        'archive',
    )
    flexmock(module.borgmatic.config.paths).should_receive('Runtime_directory').and_return(
        flexmock(),
    )
    flexmock(module).should_receive('load_config_paths_from_archive').and_return(
        (('/tmp/*/borgmatic/bootstrap/config.yaml',), 4),
    )
    bootstrap_arguments = flexmock(
        repository='repo',
        archive='archive',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()
    flexmock(module.borgmatic.config.paths).should_receive('Runtime_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    extract_process = flexmock(
        stdout=flexmock(
            read=lambda: (
                '{"borgmatic_version": "2.2.3", "config_paths": ["borgmatic/config.yaml"]}'
            ),
        ),
    )
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').with_args(
        False,
        'repo',
        'archive',
        ['sh:tmp/*/borgmatic/bootstrap/config.yaml'],
        object,
        local_borg_version,
        global_arguments,
        local_path='borg7',
        remote_path='borg8',
        extract_to_stdout=False,
        destination_path='dest',
        strip_components=5,  # 1 for the user argument + 4 for "/tmp/*/borgmatic/bootstrap"
    ).and_return(
        extract_process,
    ).once()

    module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)


def test_run_bootstrap_with_latest_archive_and_invalid_info_json_raises():
    flexmock(module).should_receive('make_bootstrap_config').and_return({})
    flexmock(module.borgmatic.borg.info).should_receive('display_archives_info').and_return(
        '{invalid'
    )
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').never()

    bootstrap_arguments = flexmock(
        repository='repo',
        archive='latest',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()

    with pytest.raises(ValueError):
        module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)


def test_run_bootstrap_with_latest_archive_and_info_json_without_command_line_raises():
    flexmock(module).should_receive('make_bootstrap_config').and_return({})
    flexmock(module.borgmatic.borg.info).should_receive('display_archives_info').and_return(
        '''
        {
            "archives": [
                {
                    "name": "host-archive1",
                    "start": "2026-08-06T12:02:53.000000"
                },
                {
                    "name": "host-archive2",
                    "start": "2026-08-06T12:04:53.000000"
                }
            ],
            "repository": {}
        }
        '''
    )
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').never()

    bootstrap_arguments = flexmock(
        repository='repo',
        archive='latest',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()

    with pytest.raises(ValueError):
        module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)


def test_run_bootstrap_with_latest_archive_and_info_json_with_empty_command_line_raises():
    flexmock(module).should_receive('make_bootstrap_config').and_return({})
    flexmock(module.borgmatic.borg.info).should_receive('display_archives_info').and_return(
        '''
        {
            "archives": [
                {
                    "command_line": [],
                    "name": "host-archive1",
                    "start": "2026-08-06T12:02:53.000000"
                },
                {
                    "command_line": [],
                    "name": "host-archive2",
                    "start": "2026-08-06T12:04:53.000000"
                }
            ],
            "repository": {}
        }
        '''
    )
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').never()

    bootstrap_arguments = flexmock(
        repository='repo',
        archive='latest',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()

    with pytest.raises(ValueError):
        module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)


def test_run_bootstrap_with_latest_archive_and_info_json_without_start_raises():
    flexmock(module).should_receive('make_bootstrap_config').and_return({})
    flexmock(module.borgmatic.borg.info).should_receive('display_archives_info').and_return(
        '''
        {
            "archives": [
                {
                    "command_line": [
                        "borg",
                        "create",
                        "--patterns-from",
                        "/tmp/patterns",
                        "--log-json",
                        "--stats",
                        "--debug",
                        "--show-rc",
                        "test.borg::{hostname}-archive"
                    ],
                    "name": "host-archive1"
                },
                {
                    "command_line": [
                        "borg",
                        "create",
                        "--patterns-from",
                        "/tmp/patterns",
                        "--log-json",
                        "--stats",
                        "--debug",
                        "--show-rc",
                        "test.borg::{hostname}-archive"
                    ],
                    "name": "host-archive2"
                }
            ],
            "repository": {}
        }
        '''
    )
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').never()

    bootstrap_arguments = flexmock(
        repository='repo',
        archive='latest',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()

    with pytest.raises(ValueError):
        module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)


def test_run_bootstrap_with_latest_archive_and_info_json_without_name_raises():
    flexmock(module).should_receive('make_bootstrap_config').and_return({})
    flexmock(module.borgmatic.borg.info).should_receive('display_archives_info').and_return(
        '''
        {
            "archives": [
                {
                    "command_line": [
                        "borg",
                        "create",
                        "--patterns-from",
                        "/tmp/patterns",
                        "--log-json",
                        "--stats",
                        "--debug",
                        "--show-rc",
                        "test.borg::{hostname}-archive1"
                    ],
                    "start": "2026-08-06T12:02:53.000000",
                    "name": "host-archive1"
                },
                {
                    "command_line": [
                        "borg",
                        "create",
                        "--patterns-from",
                        "/tmp/patterns",
                        "--log-json",
                        "--stats",
                        "--debug",
                        "--show-rc",
                        "test.borg::{hostname}-archive2"
                    ],
                    "start": "2026-08-06T12:04:53.000000",
                    "name": "host-archive2"
                }
            ],
            "repository": {}
        }

        '''
    )
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').never()

    bootstrap_arguments = flexmock(
        repository='repo',
        archive='latest',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()

    with pytest.raises(ValueError):
        module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)


def test_run_bootstrap_with_latest_archive_and_multiple_latests_raises():
    flexmock(module).should_receive('make_bootstrap_config').and_return({})
    flexmock(module.borgmatic.borg.info).should_receive('display_archives_info').and_return(
        '''
        {
            "archives": [
                {
                    "command_line": [
                        "borg",
                        "create",
                        "--patterns-from",
                        "/tmp/patterns",
                        "--log-json",
                        "--stats",
                        "--debug",
                        "--show-rc",
                        "test.borg::{hostname}-archive1"
                    ],
                    "start": "2026-08-06T12:02:53.000000",
                    "name": "host-archive1"
                },
                {
                    "command_line": [
                        "borg",
                        "create",
                        "--patterns-from",
                        "/tmp/patterns",
                        "--log-json",
                        "--stats",
                        "--debug",
                        "--show-rc",
                        "test.borg::{hostname}-archive2"
                    ],
                    "start": "2026-08-06T12:04:53.000000",
                    "name": "host-archive2"
                }
            ],
            "repository": {}
        }

        '''
    )
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').never()

    bootstrap_arguments = flexmock(
        repository='repo',
        archive='latest',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()

    with pytest.raises(ValueError) as error:
        module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)

    assert 'multiple' in str(error)


def test_run_bootstrap_with_latest_archive_with_one_latest_does_not_raise():
    flexmock(module).should_receive('make_bootstrap_config').and_return({})
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').and_return(
        'archive',
    )
    flexmock(module.borgmatic.config.paths).should_receive('Runtime_directory').and_return(
        flexmock(),
    )
    flexmock(module).should_receive('load_config_paths_from_archive').and_return(
        (('/borgmatic/config.yaml',), 1),
    )
    flexmock(module.borgmatic.config.paths).should_receive('Runtime_directory').and_return(
        flexmock(),
    )
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    extract_process = flexmock(
        stdout=flexmock(
            read=lambda: (
                '{"borgmatic_version": "2.2.3", "config_paths": ["borgmatic/config.yaml"]}'
            ),
        ),
    )
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').and_return(
        extract_process,
    ).once()
    flexmock(module.borgmatic.borg.info).should_receive('display_archives_info').and_return(
        '''
        {
            "archives": [
                {
                    "command_line": [
                        "borg",
                        "create",
                        "--patterns-from",
                        "/tmp/patterns",
                        "--log-json",
                        "--stats",
                        "--debug",
                        "--show-rc",
                        "test.borg::{hostname}-archive"
                    ],
                    "start": "2026-08-06T12:02:53.000000",
                    "name": "host-archive1"
                },
                {
                    "command_line": [
                        "borg",
                        "create",
                        "--patterns-from",
                        "/tmp/patterns",
                        "--log-json",
                        "--stats",
                        "--debug",
                        "--show-rc",
                        "test.borg::{hostname}-archive"
                    ],
                    "start": "2026-08-06T12:04:53.000000",
                    "name": "host-archive2"
                }
            ],
            "repository": {}
        }

        '''
    )

    bootstrap_arguments = flexmock(
        repository='repo',
        archive='latest',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()

    module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)


def test_run_bootstrap_translates_command_line_arguments_to_config():
    config = {}
    flexmock(module).should_receive('make_bootstrap_config').and_return(config)
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').with_args(
        'repo',
        'archive',
        config,
        object,
        object,
        local_path='borg7',
        remote_path='borg8',
    ).and_return('archive')
    flexmock(module.borgmatic.config.paths).should_receive('Runtime_directory').and_return(
        flexmock(),
    )
    flexmock(module).should_receive('load_config_paths_from_archive').and_return(
        (('/borgmatic/config.yaml',), 1),
    )
    bootstrap_arguments = flexmock(
        repository='repo',
        archive='archive',
        destination='dest',
        strip_components=1,
        user_runtime_directory='/borgmatic',
        ssh_command='ssh -i key',
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    extract_process = flexmock(
        stdout=flexmock(
            read=lambda: (
                '{"borgmatic_version": "2.2.3", "config_paths": ["borgmatic/config.yaml"]}'
            ),
        ),
    )
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').with_args(
        False,
        'repo',
        'archive',
        object,
        {'progress': False},
        object,
        object,
        extract_to_stdout=False,
        destination_path='dest',
        # 1 for the arguments-supplied strip components + 1 for the load_config_paths() value.
        strip_components=2,
        local_path='borg7',
        remote_path='borg8',
    ).and_return(extract_process).once()

    module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)


def test_run_bootstrap_with_all_strip_components_uses_it():
    config = {}
    flexmock(module).should_receive('make_bootstrap_config').and_return(config)
    flexmock(module.borgmatic.borg.repo_list).should_receive('resolve_archive_name').with_args(
        'repo',
        'archive',
        config,
        object,
        object,
        local_path='borg7',
        remote_path='borg8',
    ).and_return('archive')
    flexmock(module.borgmatic.config.paths).should_receive('Runtime_directory').and_return(
        flexmock(),
    )
    flexmock(module).should_receive('load_config_paths_from_archive').and_return(
        (('/borgmatic/config.yaml',), 1),
    )
    bootstrap_arguments = flexmock(
        repository='repo',
        archive='archive',
        destination='dest',
        strip_components='all',
        user_runtime_directory='/borgmatic',
        ssh_command=None,
        local_path='borg7',
        remote_path='borg8',
        progress=None,
    )
    global_arguments = flexmock(
        dry_run=False,
    )
    local_borg_version = flexmock()
    flexmock(module.borgmatic.config.paths).should_receive(
        'make_runtime_directory_glob',
    ).replace_with(lambda path: path)
    extract_process = flexmock(
        stdout=flexmock(
            read=lambda: (
                '{"borgmatic_version": "2.2.3", "config_paths": ["borgmatic/config.yaml"]}'
            ),
        ),
    )
    flexmock(module.borgmatic.borg.extract).should_receive('extract_archive').with_args(
        False,
        'repo',
        'archive',
        object,
        {'progress': False},
        object,
        object,
        extract_to_stdout=False,
        destination_path='dest',
        strip_components='all',
        local_path='borg7',
        remote_path='borg8',
    ).and_return(extract_process).once()

    module.run_bootstrap(bootstrap_arguments, global_arguments, local_borg_version)
