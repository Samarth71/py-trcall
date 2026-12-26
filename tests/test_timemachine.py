import asyncio

import pytest

from trcall import ReplayMiss, TimeMachine


def test_record_then_replay_values_and_errors(tmp_path):
    tape = tmp_path / "tape.json"
    state = {"n": 0}

    def make(mode):
        @TimeMachine(tape, mode)
        def api(x):
            state["n"] += 1
            if state["n"] == 1:
                raise ConnectionError("down")
            return {"x": x}
        return api

    real = make("record")
    with pytest.raises(ConnectionError):
        real(1)
    assert real(1) == {"x": 1}

    fake = make("replay")
    with pytest.raises(ConnectionError, match="down"):
        fake(1)
    assert fake(1) == {"x": 1} == fake(1)
    assert state["n"] == 2
    with pytest.raises(ReplayMiss):
        fake(2)


def test_async_auto(tmp_path):
    calls = []

    @TimeMachine(tmp_path / "t.json")
    async def api():
        calls.append(1)
        return 7

    assert asyncio.run(api()) == 7 == asyncio.run(api())
    assert len(calls) == 1


def test_rejects_lossy_values(tmp_path):
    with pytest.raises(TypeError):
        TimeMachine(tmp_path / "t.json")(lambda: (1, 2))()
