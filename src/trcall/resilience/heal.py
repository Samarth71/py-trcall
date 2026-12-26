"""Repair the cause of a failure, then call again."""
import functools
import inspect

from .._utils import is_async


def heal(fixes, max_heals=2):
    """Run a fix for a known error and retry the call.

    fixes maps an exception type to a function that receives the exception.
    The first matching entry wins. Unknown errors are raised unchanged, and so
    is the error after `max_heals` repairs. Only for calls safe to repeat.
    """
    if max_heals < 1:
        raise ValueError("max_heals must be >= 1")

    def find(exc):
        return next((fix for kind, fix in fixes.items() if isinstance(exc, kind)), None)

    def decorate(func):
        if is_async(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                for attempt in range(max_heals + 1):
                    try:
                        return await func(*args, **kwargs)
                    except Exception as exc:
                        fix = find(exc)
                        if fix is None or attempt == max_heals:
                            raise
                        result = fix(exc)
                        if inspect.isawaitable(result):
                            await result
            return async_wrapper

        for fix in fixes.values():
            if is_async(fix):
                raise TypeError("async fixes need an async function")

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_heals + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as exc:
                    fix = find(exc)
                    if fix is None or attempt == max_heals:
                        raise
                    fix(exc)
        return wrapper

    return decorate
