import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from trcall import CircuitOpen, TimeMachine, bulkhead, cache, guard, retry
from trcall.cli import main


def test_open_circuit_is_not_retried():
    waits = []

    def down():
        raise ConnectionError

    g = guard(retries=5, delay=0, breaker_failures=1)(down)
    with pytest.raises(CircuitOpen):
        g()
    h = retry(5, delay=0, on_retry=lambda *a: waits.append(a))(g)
    with pytest.raises(CircuitOpen):
        h()
    assert waits == []


def test_stats_count_errors_hidden_by_default():
    g = guard(default=0)(lambda: 1 / 0)
    assert g() == 0
    assert g.stats.as_dict()["errors"] == 1


def test_replayed_keyerror_matches_original(tmp_path):
    def f():
        raise KeyError("name")

    for mode in ("record", "replay"):
        with pytest.raises(KeyError) as info:
            TimeMachine(tmp_path / "t.json", mode)(f)()
        assert info.value.args == ("name",)


def test_cli_not_executable(tmp_path):
    script = tmp_path / "x"
    script.write_text("hi")
    assert main(["--", str(script)]) == 126


@pytest.mark.parametrize("size", [1, 2, 8])
def test_bulkhead_never_exceeds_limit(size):
    lock, live, peak = threading.Lock(), [0], [0]

    @bulkhead(size)
    def work(_):
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
        threading.Event().wait(0.001)
        with lock:
            live[0] -= 1

    with ThreadPoolExecutor(20) as pool:
        list(pool.map(work, range(200)))
    assert peak[0] <= size


def test_cache_and_stats_under_threads():
    g = guard(ttl=60)(lambda x: x * 2)
    with ThreadPoolExecutor(20) as pool:
        assert list(pool.map(g, range(2000))) == [x * 2 for x in range(2000)]
    assert g.stats.as_dict()["calls"] == 2000


def test_tape_survives_concurrent_writes(tmp_path):
    f = TimeMachine(tmp_path / "t.json", "record")(lambda x: x)
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(f, range(100)))
    g = TimeMachine(tmp_path / "t.json", "replay")(lambda x: x)
    assert [g(i) for i in range(100)] == list(range(100))


@pytest.mark.parametrize("value", [None, True, 0, 1.5, "हिंदी", [], {}, {"a": [1, None]}])
def test_tape_value_types(tmp_path, value):
    for mode in ("record", "replay"):
        assert TimeMachine(tmp_path / "t.json", mode)(lambda: value)() == value


@pytest.mark.parametrize("kwargs", [{"retries": -1}, {"seconds": 0}, {"rate": 0},
                                    {"max_concurrent": 0}, {"ttl": 0},
                                    {"breaker_failures": 0}])
def test_bad_config_fails_early(kwargs):
    with pytest.raises(ValueError):
        guard(**kwargs)(lambda: 1)


def test_cache_separates_types():
    g = cache()(lambda x: type(x).__name__)
    assert (g(1), g(1.0), g(True)) == ("int", "float", "bool")


def test_async_load():
    @guard(seconds=2, max_concurrent=5, retries=1, delay=0)
    async def f(x):
        await asyncio.sleep(0)
        return x

    async def run():
        return await asyncio.gather(*(f(i) for i in range(500)))

    assert asyncio.run(run()) == list(range(500))
