import asyncio
import functools
import threading
import time

from .._utils import is_async
from ..errors import RateLimited


class RateLimiter:
    """Token bucket: `calls` per `period` seconds, shared by everything it decorates.

    block=True waits for a slot; block=False raises RateLimited.
    """

    def __init__(self, calls, period=1.0, block=True):
        if calls < 1 or period <= 0:
            raise ValueError("calls must be >= 1 and period > 0")
        self.capacity = calls
        self.rate = calls / period
        self.block = block
        self._tokens = float(calls)
        self._last = time.monotonic()
        self._lock = threading.Lock()

    def _take(self):
        """Return 0 if a token was taken, else seconds to wait."""
        with self._lock:
            now = time.monotonic()
            self._tokens = min(self.capacity, self._tokens + (now - self._last) * self.rate)
            self._last = now
            if self._tokens >= 1:
                self._tokens -= 1
                return 0
            wait = (1 - self._tokens) / self.rate
            if not self.block:
                raise RateLimited(f"rate limit hit, retry in {wait:.2f}s")
            return wait

    def __call__(self, func):
        if is_async(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                while wait := self._take():
                    await asyncio.sleep(wait)
                return await func(*args, **kwargs)
            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            while wait := self._take():
                time.sleep(wait)
            return func(*args, **kwargs)
        return wrapper
