import logging
import os

logger = logging.getLogger(__name__)


class File_descriptor_reference(str):
    '''
    A wrapper for a plain string that indicates to any consumers that the string references a file
    descriptor. For convenience, it also includes that file descriptor as an integer attribute.
    Because this is a string subclass, it works anywhere a plain string works.

    The basic idea is that as borgmatic code passes around a string that references a file
    descriptor for eventual passing to another process, this class allows it to encode the original
    file descriptor integer as well so that calling code can close (and therefore not leak) the file
    descriptor as soon as the process starts. See execute.py:execute_command() and related
    functions.

    Note that a File_descriptor_reference gets converted to a standard string if it's joined or
    otherwise transformed—which strips it of the metadata needed to close its file descriptor.
    '''

    def __new__(cls, value, file_descriptor):
        '''
        Given this class, a string value referencing a file descriptor, and that file descriptor as
        an integer, return a new instance with those values and a "file_descriptor" attribute.
        '''
        instance = super().__new__(cls, value)
        instance.file_descriptor = file_descriptor

        return instance


def close_file_descriptors(possible_references):
    '''
    Given a sequence of strings, some of which are File_descriptor_reference instances, check for
    those instances and close their file descriptors. If closing fails, log the error rather than
    raising, so close_file_descriptors() is safe to use as a cleanup function without obscuring
    other errors.
    '''
    for reference in possible_references:
        if isinstance(reference, File_descriptor_reference):
            try:
                os.close(reference.file_descriptor)
            except OSError as error:
                logger.warning(
                    f'Failed to close file descriptor {reference.file_descriptor}: {error}'
                )


def close_process_file_descriptors(processes):
    '''
    Given a sequence of processes as subprocess.Popen instances, close their stdout and stderr file
    descriptors, if any. If closing fails, log the error rather than raising, so
    close_process_file_descriptors() is safe to use as a cleanup function without obscuring other
    errors.
    '''
    for process in processes:
        for reader in (process.stdout, process.stderr):
            try:
                if reader is not None:
                    reader.close()
            except OSError as error:
                logger.warning(f'Failed to close process file descriptor {reader.name}: {error}')
