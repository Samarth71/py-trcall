import asyncio
import functools
import threading
import weakref

from .._utils import is_async
from ..errors import BulkheadFull


def bulkhead(limit, block=True):
    """Allow at most `limit` calls of a function to run at the same time."""
    if limit < 1:
        raise ValueError("limit must be >= 1")

    def decorate(func):
        full = f"{func.__qualname__} already has {limit} calls running"
        if is_async(func):
            slots = weakref.WeakKeyDictionary()  # one semaphore per event loop

            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                loop = asyncio.get_running_loop()
                sem = slots.get(loop)
                if sem is None:
                    sem = slots[loop] = asyncio.Semaphore(limit)
                if not block and sem.locked():
                    raise BulkheadFull(full)
                async with sem:
                    return await func(*args, **kwargs)
            return async_wrapper

        sem = threading.BoundedSemaphore(limit)

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if not sem.acquire(blocking=block):
                raise BulkheadFull(full)
            try:
                return func(*args, **kwargs)
            finally:
                sem.release()
        return wrapper

    return decorate
