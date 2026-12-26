import asyncio
import functools
import threading
import time
from collections import OrderedDict
from concurrent.futures import Future

from .._utils import is_async

_MISSING = object()


def cache(ttl=60.0, maxsize=128):
    """Cache results for `ttl` seconds, evicting least recently used.

    Arguments must be hashable. Errors are not cached.
    """
    if ttl <= 0 or maxsize < 1:
        raise ValueError("ttl must be > 0 and maxsize >= 1")

    def decorate(func):
        store = OrderedDict()
        lock = threading.Lock()

        def make_key(args, kwargs):
            items = tuple(sorted(kwargs.items()))
            types = tuple(type(v) for v in args) + tuple(type(v) for _, v in items)
            return args, items, types

        def get(key):
            with lock:
                hit = store.get(key)
                if hit is None:
                    return _MISSING
                if hit[0] < time.monotonic():
                    del store[key]
                    return _MISSING
                store.move_to_end(key)
                return hit[1]

        def put(key, value):
            with lock:
                store[key] = (time.monotonic() + ttl, value)
                store.move_to_end(key)
                while len(store) > maxsize:
                    store.popitem(last=False)

        def clear():
            with lock:
                store.clear()

        # Callers that miss the same key at the same time share one real call.
        inflight = {}

        if is_async(func):
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                key = make_key(args, kwargs)
                value = get(key)
                if value is not _MISSING:
                    return value
                slot = (asyncio.get_running_loop(), key)
                task = inflight.get(slot)
                if task is asyncio.current_task():
                    return await func(*args, **kwargs)  # recursion
                if task is None:
                    task = inflight[slot] = asyncio.ensure_future(func(*args, **kwargs))

                    def finished(done):
                        inflight.pop(slot, None)
                        if not done.cancelled() and done.exception() is None:
                            put(key, done.result())

                    task.add_done_callback(finished)
                return await asyncio.shield(task)
        else:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                key = make_key(args, kwargs)
                value = get(key)
                if value is not _MISSING:
                    return value
                me = threading.get_ident()
                with lock:
                    entry = inflight.get(key)
                    leader = entry is None
                    if leader:
                        entry = inflight[key] = (Future(), me)
                future, owner = entry
                if not leader:
                    if owner == me:
                        return func(*args, **kwargs)  # recursion
                    return future.result()
                try:
                    value = func(*args, **kwargs)
                    put(key, value)
                    future.set_result(value)
                    return value
                except BaseException as exc:
                    future.set_exception(exc)
                    raise
                finally:
                    with lock:
                        inflight.pop(key, None)

        wrapper.cache_clear = clear
        return wrapper

    return decorate
