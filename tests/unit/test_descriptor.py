from flexmock import flexmock

from borgmatic import descriptor as module


def test_file_descriptor_reference_stores_arguments():
    reference = module.File_descriptor_reference('3', file_descriptor=3)

    assert str(reference) == '3'
    assert reference.file_descriptor == 3


def test_close_file_descriptors_only_closes_file_descriptor_references():
    flexmock(module.os).should_receive('close').with_args(3).once()
    flexmock(module.os).should_receive('close').with_args(4).once()

    module.close_file_descriptors(
        (
            'not a descriptor reference',
            module.File_descriptor_reference('3', file_descriptor=3),
            'something else',
            module.File_descriptor_reference('/dev/fd/4', file_descriptor=4),
        )
    )


def test_close_file_descriptors_with_close_error_does_not_raise():
    flexmock(module.os).should_receive('close').with_args(3).and_raise(OSError).once()
    flexmock(module.os).should_receive('close').with_args(4).once()

    module.close_file_descriptors(
        (
            module.File_descriptor_reference('3', file_descriptor=3),
            module.File_descriptor_reference('/dev/fd/4', file_descriptor=4),
        )
    )


def test_close_process_file_descriptors_closes_non_none_descriptors():
    (stdout := flexmock()).should_receive('close').once()
    (stderr := flexmock()).should_receive('close').once()

    module.close_process_file_descriptors(
        (
            flexmock(stdout=None, stderr=stderr),
            flexmock(stdout=stdout, stderr=None),
            flexmock(stdout=None, stderr=None),
        )
    )


def test_close_process_file_descriptors_with_close_error_does_not_raise():
    (stdout := flexmock(name='7')).should_receive('close').and_raise(OSError).once()
    (stderr := flexmock()).should_receive('close').once()

    module.close_process_file_descriptors(
        (
            flexmock(stdout=None, stderr=stderr),
            flexmock(stdout=stdout, stderr=None),
            flexmock(stdout=None, stderr=None),
        )
    )
