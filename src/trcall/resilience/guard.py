import functools
import sys
import threading
import time

from .._utils import is_async
from .breaker import CircuitBreaker
from .bulkhead import bulkhead
from .cache import cache
from .ratelimit import RateLimiter
from .retry import retry
from .timeout import timeout

_NONE = object()


class Stats:
    """Thread-safe counters for one guarded function."""

    def __init__(self):
        self._lock = threading.Lock()
        self.calls = self.errors = 0
        self.total_seconds = 0.0

    def record(self, seconds, failed):
        with self._lock:
            self.calls += 1
            self.errors += failed
            self.total_seconds += seconds

    def as_dict(self):
        with self._lock:
            average = self.total_seconds / self.calls if self.calls else 0.0
            return {"calls": self.calls, "errors": self.errors, "avg_seconds": average}


def guard(*, retries=0, delay=0.5, seconds=None, on=(Exception,), breaker_failures=None,
          reset_after=30.0, rate=None, per=1.0, max_concurrent=None, ttl=None,
          default=_NONE):
    """All protections in one decorator. Every option is off unless you set it.

    Order, outermost first: stats, default, cache, retry, breaker,
    rate limit, concurrency limit, timeout. Errors hidden by default still count.
    """
    if retries < 0:
        raise ValueError("retries must be >= 0")

    def decorate(func):
        wrapped = func
        if seconds is not None:
            wrapped = timeout(seconds)(wrapped)
        if max_concurrent is not None:
            wrapped = bulkhead(max_concurrent)(wrapped)
        if rate is not None:
            wrapped = RateLimiter(rate, per)(wrapped)
        if breaker_failures is not None:
            wrapped = CircuitBreaker(breaker_failures, reset_after, on)(wrapped)
        if retries:
            wrapped = retry(retries + 1, delay, on=on)(wrapped)
        if ttl is not None:
            wrapped = cache(ttl)(wrapped)
        clear = getattr(wrapped, "cache_clear", None)

        stats = Stats()

        if is_async(func):
            @functools.wraps(func)
            async def final(*args, **kwargs):
                start, failed = time.monotonic(), True
                try:
                    result = await wrapped(*args, **kwargs)
                    failed = False
                    return result
                except Exception:
                    if default is _NONE:
                        raise
                    return default(sys.exc_info()[1]) if callable(default) else default
                finally:
                    stats.record(time.monotonic() - start, failed)
        else:
            @functools.wraps(func)
            def final(*args, **kwargs):
                start, failed = time.monotonic(), True
                try:
                    result = wrapped(*args, **kwargs)
                    failed = False
                    return result
                except Exception:
                    if default is _NONE:
                        raise
                    return default(sys.exc_info()[1]) if callable(default) else default
                finally:
                    stats.record(time.monotonic() - start, failed)

        final.stats = stats
        if clear:
            final.cache_clear = clear
        return final

    return decorate
