import functools
import threading
import time

from .._utils import is_async
from ..errors import CircuitOpen


class CircuitBreaker:
    """Stop calling a service that keeps failing.

    closed -> open after `failures` consecutive errors.
    open -> half-open after `reset_after` seconds (one trial call).
    """

    def __init__(self, failures=5, reset_after=30.0, on=(Exception,)):
        if failures < 1:
            raise ValueError("failures must be >= 1")
        self.failures = failures
        self.reset_after = reset_after
        self.on = on
        self._lock = threading.Lock()
        self._count = 0
        self._opened_at = None
        self._trial = False
        self._generation = 0  # grows each time the circuit opens

    @property
    def state(self):
        with self._lock:
            if self._opened_at is None:
                return "closed"
            if time.monotonic() - self._opened_at >= self.reset_after:
                return "half-open"
            return "open"

    def _before(self):
        with self._lock:
            if self._opened_at is None:
                return False, self._generation
            if self._trial or time.monotonic() - self._opened_at < self.reset_after:
                raise CircuitOpen("circuit is open, call skipped")
            self._trial = True
            return True, self._generation

    def _after(self, ok, token):
        trial, generation = token
        with self._lock:
            if generation != self._generation:
                return  # started before the circuit opened: too old to count
            if trial:
                self._trial = False
            if ok:
                self._count = 0
                self._opened_at = None
                return
            self._count += 1
            if trial or self._count >= self.failures:
                self._opened_at = time.monotonic()
                self._generation += 1

    def _release(self, token):
        if token[0]:
            with self._lock:
                self._trial = False

    def __call__(self, func):
        if is_async(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                token = self._before()
                try:
                    result = await func(*args, **kwargs)
                except self.on:
                    self._after(False, token)
                    raise
                except BaseException:
                    self._release(token)
                    raise
                self._after(True, token)
                return result
            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            token = self._before()
            try:
                result = func(*args, **kwargs)
            except self.on:
                self._after(False, token)
                raise
            except BaseException:
                self._release(token)
                raise
            self._after(True, token)
            return result
        return wrapper
