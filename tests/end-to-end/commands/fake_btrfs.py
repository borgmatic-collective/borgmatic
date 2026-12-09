import argparse
import os
import shutil
import sys


def parse_arguments(*unparsed_arguments):
    global_parser = argparse.ArgumentParser(add_help=False)
    action_parsers = global_parser.add_subparsers(dest='action')

    subvolume_parser = action_parsers.add_parser('subvolume')
    subvolume_subparser = subvolume_parser.add_subparsers(dest='subaction')

    show_parser = subvolume_subparser.add_parser('show')
    show_parser.add_argument('subvolume_path')

    snapshot_parser = subvolume_subparser.add_parser('snapshot')
    snapshot_parser.add_argument('subvolume_path')
    snapshot_parser.add_argument('snapshot_path')

    delete_parser = subvolume_subparser.add_parser('delete')
    delete_parser.add_argument('snapshot_path')

    property_parser = action_parsers.add_parser('property')
    property_subparser = property_parser.add_subparsers(dest='subaction')
    get_parser = property_subparser.add_parser('get')
    get_parser.add_argument('-t', dest='type')
    get_parser.add_argument('subvolume_path')
    get_parser.add_argument('property_name')

    return (global_parser, global_parser.parse_args(unparsed_arguments))


def print_subvolume_show(arguments):
    # borgmatic doesn't currently parse the output of "btrfs subvolume show"—it's just checking the
    # exit code—so what we print in response doesn't matter in this test.
    print('Totally legit btrfs subvolume!')


def main():
    (global_parser, arguments) = parse_arguments(*sys.argv[1:])

    if not hasattr(arguments, 'subaction'):
        global_parser.print_help()
        sys.exit(1)

    if arguments.subaction == 'show':
        print_subvolume_show(arguments)
    elif arguments.subaction == 'snapshot':
        subvolume_path = os.environ.get('BTRFS_TEST_SUBVOLUME_PATH')
        source_path = os.environ.get('BTRFS_TEST_SOURCE_PATH')
        assert subvolume_path, 'BTRFS_TEST_SUBVOLUME_PATH environment variable is missing'
        assert source_path, 'BTRFS_TEST_SOURCE_PATH environment variable is missing'

        source_path_fragment = os.path.relpath(source_path, subvolume_path)
        subdirectory = os.path.join(arguments.snapshot_path, source_path_fragment)

        os.makedirs(subdirectory, mode=0o700, exist_ok=True)
        test_file = open(os.path.join(subdirectory, 'file.txt'), 'w')
        test_file.write('contents')
        test_file.close()
    elif arguments.subaction == 'delete':
        subdirectory = os.path.join(arguments.snapshot_path)
        shutil.rmtree(subdirectory)
    elif arguments.action == 'property' and arguments.subaction == 'get':
        print(f'{arguments.property_name}=false')


if __name__ == '__main__':
    main()
