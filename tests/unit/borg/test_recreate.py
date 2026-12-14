import logging
import shlex

from flexmock import flexmock

from borgmatic.borg import recreate as module

from ..test_verbosity import insert_logging_mock


def insert_execute_command_mock(command, working_directory=None, borg_exit_codes=None):
    flexmock(module.borgmatic.borg.environment).should_receive('make_environment')
    flexmock(module.borgmatic.execute).should_receive('execute_command').with_args(
        full_command=command,
        output_log_level=module.logging.INFO,
        environment=None,
        working_directory=working_directory,
        borg_local_path=command[0],
        borg_exit_codes=borg_exit_codes,
    ).once()


def test_recreate_archive_calls_borg_with_required_flags():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(('borg', 'recreate', '--log-json', '--repo', 'repo'))
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        remote_path=None,
        patterns=None,
    )


def test_recreate_archive_with_dry_run_calls_borg_with_dry_run_flag():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(('borg', 'recreate', '--log-json', '--dry-run', '--repo', 'repo'))
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=True),
        local_path='borg',
        remote_path=None,
        patterns=None,
    )


def test_recreate_archive_with_remote_path():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').with_args(
        module.borgmatic.borg.feature.Feature.SEPARATE_REPOSITORY_ARCHIVE, object
    ).and_return(True)
    flexmock(module.borgmatic.borg.feature).should_receive('available').with_args(
        module.borgmatic.borg.feature.Feature.REMOTE_PATH_ENVIRONMENT_VARIABLE, object
    ).and_return(False)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--remote-path', 'borg1', '--log-json', '--repo', 'repo')
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        remote_path='borg1',
        patterns=None,
    )


def test_recreate_archive_with_feature_available_omits_remote_path():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').with_args(
        module.borgmatic.borg.feature.Feature.SEPARATE_REPOSITORY_ARCHIVE, object
    ).and_return(True)
    flexmock(module.borgmatic.borg.feature).should_receive('available').with_args(
        module.borgmatic.borg.feature.Feature.REMOTE_PATH_ENVIRONMENT_VARIABLE, object
    ).and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(('borg', 'recreate', '--log-json', '--repo', 'repo'))
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        remote_path='borg1',
        patterns=None,
    )


def test_recreate_archive_with_lock_wait():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--lock-wait', '5', '--repo', 'repo')
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={'lock_wait': '5'},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_extra_borg_options():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--extra', 'value with space', '--repo', 'repo')
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={'extra_borg_options': {'recreate': '--extra "value with space"'}},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_log_info():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(('borg', 'recreate', '--log-json', '--info', '--repo', 'repo'))
    insert_logging_mock(logging.INFO)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_log_debug():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--debug', '--show-rc', '--repo', 'repo')
    )
    insert_logging_mock(logging.DEBUG)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_list_config_calls_borg_with_list_flag():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return(
        'AME+-',
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--list', '--filter', 'AME+-', '--repo', 'repo'),
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={'list_details': True},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_patterns_from_flag():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    mock_patterns_file = flexmock(name='patterns_file')
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module).should_receive('write_patterns_file').and_return(mock_patterns_file)
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--patterns-from', 'patterns_file', '--repo', 'repo'),
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=['pattern1', 'pattern2'],
    )


def test_recreate_archive_with_exclude_flags():
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(
        ('--exclude', 'pattern'),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--exclude', 'pattern', '--repo', 'repo')
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={'exclude_patterns': ['pattern']},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_target_flag():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--target', 'new-archive', '--repo', 'repo')
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target='new-archive',
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_comment_flag():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        (
            'borg',
            'recreate',
            '--log-json',
            '--comment',
            shlex.quote('This is a test comment'),
            '--repo',
            'repo',
        ),
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment='This is a test comment',
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_timestamp_flag():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--timestamp', '2023-10-01T12:00:00', '--repo', 'repo'),
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp='2023-10-01T12:00:00',
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_compression_flag():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--compression', 'lz4', '--repo', 'repo')
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={'compression': 'lz4'},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_chunker_params_flag():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--chunker-params', '19,23,21,4095', '--repo', 'repo'),
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={'chunker_params': '19,23,21,4095'},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_recompress_flag():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--recompress', 'always', '--repo', 'repo')
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={'recompress': 'always'},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives=None,
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_match_archives_star():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(('borg', 'recreate', '--log-json', '--repo', 'repo'))
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives='*',
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_match_archives_regex():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(('borg', 'recreate', '--log-json', '--repo', 'repo'))
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives='re:.*',
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_match_archives_shell():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').and_return(())
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(
        (
            '--repo',
            'repo',
        ),
    )
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(('borg', 'recreate', '--log-json', '--repo', 'repo'))
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives='sh:*',
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_match_archives_and_feature_available_calls_borg_with_match_archives():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.logger).should_receive('warning').never()
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').with_args(
        'foo-*',
        None,
        '1.2.3',
    ).and_return(('--match-archives', 'foo-*'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive('make_repository_flags').and_return(
        ('--repo', 'repo'),
    )
    flexmock(module.borgmatic.borg.flags).should_receive('make_repository_archive_flags').never()
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--repo', 'repo', '--match-archives', 'foo-*')
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive=None,
        config={'match_archives': 'foo-*'},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives='foo-*',
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_archives_flag_and_feature_available_calls_borg_with_match_archives():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.logger).should_receive('warning').never()
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').with_args(
        'archive',
        None,
        '1.2.3',
    ).and_return(('--match-archives', 'archive'))
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(True)
    flexmock(module.borgmatic.borg.flags).should_receive('make_repository_flags').and_return(
        ('--repo', 'repo'),
    )
    flexmock(module.borgmatic.borg.flags).should_receive('make_repository_archive_flags').never()
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(
        ('borg', 'recreate', '--log-json', '--repo', 'repo', '--match-archives', 'archive'),
    )
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={'match_archives': 'foo-*'},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives='foo-*',
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_match_archives_and_feature_not_available_calls_borg_without_match_archives_and_logs_warning():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.logger).should_receive('warning').once()
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').never()
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.flags).should_receive('make_repository_flags').and_return(
        ('repo',),
    )
    flexmock(module.borgmatic.borg.flags).should_receive('make_repository_archive_flags').never()
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(('borg', 'recreate', '--log-json', 'repo'))
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive=None,
        config={'match_archives': 'foo-*'},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives='foo-*',
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )


def test_recreate_archive_with_archives_flags_and_feature_not_available_calls_borg_with_combined_repo_and_archive_and_logs_warning():
    flexmock(module.borgmatic.borg.flags).should_receive('make_exclude_flags').and_return(())
    flexmock(module.logger).should_receive('warning').once()
    flexmock(module.borgmatic.config.paths).should_receive('get_working_directory').and_return(None)
    flexmock(module.borgmatic.borg.pattern).should_receive('write_patterns_file').and_return(None)
    flexmock(module.borgmatic.borg.flags).should_receive('make_list_filter_flags').and_return('')
    flexmock(module.borgmatic.borg.flags).should_receive('make_match_archives_flags').never()
    flexmock(module.borgmatic.borg.feature).should_receive('available').and_return(False)
    flexmock(module.borgmatic.borg.flags).should_receive(
        'make_repository_archive_flags',
    ).and_return(('repo::archive',))
    flexmock(module.borgmatic.borg.flags).should_receive('make_repository_flags').never()
    flexmock(module.contextlib).should_receive('closing').and_return(flexmock())
    insert_execute_command_mock(('borg', 'recreate', '--log-json', 'repo::archive'))
    insert_logging_mock(logging.WARNING)

    module.recreate_archive(
        repository='repo',
        archive='archive',
        config={'match_archives': 'foo-*'},
        local_borg_version='1.2.3',
        recreate_arguments=flexmock(
            list=None,
            target=None,
            comment=None,
            timestamp=None,
            match_archives='foo-*',
        ),
        global_arguments=flexmock(dry_run=False),
        local_path='borg',
        patterns=None,
    )
