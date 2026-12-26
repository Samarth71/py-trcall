import asyncio
import time

import pytest

from trcall import (CircuitBreaker, CircuitOpen, RateLimited, RateLimiter,
                   TimeoutExceeded, cache, fallback, retry, timeout)


def flaky(fails):
    calls = []

    def f():
        calls.append(1)
        if len(calls) <= fails:
            raise ConnectionError("x")
        return "ok"
    return f, calls


def test_retry_success_and_giveup():
    f, calls = flaky(2)
    assert retry(3, delay=0)(f)() == "ok" and len(calls) == 3
    f, calls = flaky(5)
    with pytest.raises(ConnectionError):
        retry(2, delay=0)(f)()
    assert len(calls) == 2


def test_retry_ignores_other_errors():
    f, calls = flaky(5)
    with pytest.raises(ConnectionError):
        retry(3, delay=0, on=(ValueError,))(f)()
    assert len(calls) == 1


def test_timeout():
    with pytest.raises(TimeoutExceeded):
        timeout(0.05)(time.sleep)(1)
    assert timeout(1)(lambda: 5)() == 5


def test_async():
    async def slow():
        await asyncio.sleep(1)

    with pytest.raises(TimeoutExceeded):
        asyncio.run(timeout(0.05)(slow)())
    f, _ = flaky(1)

    async def af():
        return f()

    assert asyncio.run(retry(2, delay=0)(af)()) == "ok"


def test_breaker_opens_and_recovers():
    f, calls = flaky(2)
    b = CircuitBreaker(failures=2, reset_after=0.05)
    g = b(f)
    for _ in range(2):
        with pytest.raises(ConnectionError):
            g()
    with pytest.raises(CircuitOpen):
        g()
    assert len(calls) == 2 and b.state == "open"
    time.sleep(0.06)
    assert g() == "ok" and b.state == "closed"


def test_ratelimit():
    g = RateLimiter(2, 10, block=False)(lambda: 1)
    g(), g()
    with pytest.raises(RateLimited):
        g()
    h = RateLimiter(1, 0.05)(lambda: 1)
    start = time.monotonic()
    h(), h()
    assert time.monotonic() - start >= 0.04


def test_cache():
    seen = []
    g = cache(ttl=0.05, maxsize=2)(lambda x: seen.append(x) or x)
    g(1), g(1)
    assert len(seen) == 1
    time.sleep(0.06)
    g(1)
    assert len(seen) == 2
    g(2), g(3), g(1)
    assert len(seen) == 5


def test_fallback():
    f, _ = flaky(9)
    assert fallback("d")(f)() == "d"
    assert fallback(lambda e: type(e).__name__)(f)() == "ConnectionError"
