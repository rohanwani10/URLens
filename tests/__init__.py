"""Keep unittest discovery independent of optional pytest and app imports."""


def load_tests(loader, tests, pattern):
    from . import test_stdlib

    return loader.loadTestsFromModule(test_stdlib)
