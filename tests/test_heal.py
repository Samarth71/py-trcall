import asyncio

import pytest

from trcall import heal


def test_fixes_then_succeeds():
    state = {}

    @heal({KeyError: lambda e: state.update(token="new")})
    def call():
        return state["token"]

    assert call() == "new"


def test_gives_up_and_ignores_unknown():
    fixed = []

    def fail(kind):
        raise kind

    f = heal({ValueError: fixed.append}, max_heals=2)(fail)
    with pytest.raises(ValueError):
        f(ValueError)
    assert len(fixed) == 2
    with pytest.raises(KeyError):
        f(KeyError)
    assert len(fixed) == 2


def test_async_fix():
    state = []

    async def connect(exc):
        state.append(1)

    @heal({ConnectionError: connect})
    async def call():
        if not state:
            raise ConnectionError
        return "ok"

    assert asyncio.run(call()) == "ok"
