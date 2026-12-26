import asyncio
import sys
import threading

import pytest

from trcall import BulkheadFull, bulkhead, guard
from trcall.cli import main


def test_guard_retry_default_stats():
    calls = []

    @guard(retries=2, delay=0, default="down")
    def bad():
        calls.append(1)
        raise ConnectionError

    assert bad() == "down" and len(calls) == 3
    assert bad.stats.as_dict()["calls"] == 1


def test_guard_async_and_errors_counted():
    @guard(seconds=1)
    async def boom():
        raise KeyError("x")

    with pytest.raises(KeyError):
        asyncio.run(boom())
    assert boom.stats.errors == 1


def test_bulkhead():
    inside, release = threading.Event(), threading.Event()

    @bulkhead(1, block=False)
    def work():
        inside.set()
        release.wait(2)

    t = threading.Thread(target=work)
    t.start()
    inside.wait(2)
    with pytest.raises(BulkheadFull):
        work()
    release.set()
    t.join()
    work()


def test_cli():
    py = sys.executable
    assert main(["-r", "0", "--", py, "-c", "pass"]) == 0
    assert main(["-r", "1", "-d", "0", "--", py, "-c", "raise SystemExit(3)"]) == 3
    assert main(["--", "no-such-command-xyz"]) == 127
