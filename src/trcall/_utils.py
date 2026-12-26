import inspect


def is_async(func):
    return inspect.iscoroutinefunction(func)
