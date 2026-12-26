import asyncio
import functools
import random
import time

from .._utils import is_async
from ..errors import CircuitOpen


def retry(attempts=3, delay=0.5, backoff=2.0, max_delay=30.0, jitter=0.1,
          on=(Exception,), on_retry=None):
    """Retry a failing call with exponential backoff and jitter.

    on_retry(attempt_number, exception, wait_seconds) is called before each wait.
    Only use it on calls that are safe to repeat.
    """
    if attempts < 1:
        raise ValueError("attempts must be >= 1")
    if delay < 0 or max_delay < 0 or jitter < 0 or backoff < 1:
        raise ValueError("delay, max_delay, jitter must be >= 0 and backoff >= 1")

    def decorate(func):
        def plan(attempt, current, exc):
            wait = min(current, max_delay) * (1 + random.uniform(0, jitter))
            if on_retry:
                on_retry(attempt, exc, wait)
            return wait, min(current * backoff, max_delay)

        if is_async(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                current = delay
                for attempt in range(1, attempts + 1):
                    try:
                        return await func(*args, **kwargs)
                    except CircuitOpen:
                        raise  # retrying an open circuit is pointless
                    except on as exc:
                        if attempt == attempts:
                            raise
                        wait, current = plan(attempt, current, exc)
                        await asyncio.sleep(wait)
            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            current = delay
            for attempt in range(1, attempts + 1):
                try:
                    return func(*args, **kwargs)
                except CircuitOpen:
                    raise  # retrying an open circuit is pointless
                except on as exc:
                    if attempt == attempts:
                        raise
                    wait, current = plan(attempt, current, exc)
                    time.sleep(wait)
        return wrapper

    return decorate
