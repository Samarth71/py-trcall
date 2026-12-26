import functools

from .._utils import is_async


def fallback(value=None, on=(Exception,)):
    """Return `value` instead of raising. A callable is called with the exception."""

    def resolve(exc):
        return value(exc) if callable(value) else value

    def decorate(func):
        if is_async(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                try:
                    return await func(*args, **kwargs)
                except on as exc:
                    return resolve(exc)
            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except on as exc:
                return resolve(exc)
        return wrapper

    return decorate
