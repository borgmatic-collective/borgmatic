import resource

IS_A_HOOK = False


def raise_number_of_files_resource_limit():
    '''
    Several borgmatic data source hooks use many file handles simultaneously, which can hit resource
    limits with large volumes of source data (many databases, etc.). So this function raises the
    soft file limit to the maximum.
    '''
    soft_limit, hard_limit = resource.getrlimit(resource.RLIMIT_NOFILE)

    if soft_limit < hard_limit:
        resource.setrlimit(resource.RLIMIT_NOFILE, (hard_limit, hard_limit))
