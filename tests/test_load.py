import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from trcall import CircuitBreaker, CircuitOpen, cache, explore


def test_cache_stampede_calls_once():
    calls = []

    @cache()
    def slow(x):
        calls.append(x)
        time.sleep(0.05)
        return x

    with ThreadPoolExecutor(50) as pool:
        assert list(pool.map(slow, [1] * 50)) == [1] * 50
    assert len(calls) == 1


def test_stampede_shares_failure():
    calls = []

    @cache()
    async def down():
        calls.append(1)
        await asyncio.sleep(0.02)
        raise ConnectionError

    async def run():
        return await asyncio.gather(*(down() for _ in range(100)), return_exceptions=True)

    assert all(isinstance(r, ConnectionError) for r in asyncio.run(run()))
    assert len(calls) == 1


def test_recursive_cache_does_not_deadlock():
    depth = []

    @cache()
    def f(x):
        depth.append(1)
        return f(x) if len(depth) == 1 else 5

    assert f(1) == 5


def test_late_success_does_not_close_open_circuit():
    breaker = CircuitBreaker(failures=1, reset_after=60)
    started, release = threading.Event(), threading.Event()

    @breaker
    def call(fail):
        if fail:
            raise ConnectionError
        started.set()
        release.wait(2)

    slow = threading.Thread(target=call, args=(False,))
    slow.start()
    started.wait(2)
    with pytest.raises(ConnectionError):
        call(True)
    release.set()
    slow.join()
    with pytest.raises(CircuitOpen):
        call(False)


def test_explore_rejects_async_scenario():
    async def scenario(chaos):
        raise AssertionError

    with pytest.raises(TypeError):
        explore(scenario)
