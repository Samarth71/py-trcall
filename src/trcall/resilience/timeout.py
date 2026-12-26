import asyncio
import contextvars
import functools
import threading

from .._utils import is_async
from ..errors import TimeoutExceeded


def timeout(seconds):
    """Stop waiting after `seconds`.

    Async functions are cancelled. Sync functions run in a daemon thread:
    Python cannot kill a thread, so the work may continue in the background.
    """
    if seconds <= 0:
        raise ValueError("seconds must be > 0")

    def decorate(func):
        message = f"{func.__qualname__} exceeded {seconds}s"

        if is_async(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                task = asyncio.ensure_future(func(*args, **kwargs))
                try:
                    done, _ = await asyncio.wait({task}, timeout=seconds)
                finally:
                    if not task.done():
                        task.cancel()
                if not done:
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                    raise TimeoutExceeded(message)
                return task.result()
            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            box = {}
            context = contextvars.copy_context()

            def target():
                try:
                    box["value"] = context.run(func, *args, **kwargs)
                except BaseException as exc:
                    box["error"] = exc

            thread = threading.Thread(target=target, daemon=True)
            thread.start()
            thread.join(seconds)
            if thread.is_alive():
                raise TimeoutExceeded(message)
            if "error" in box:
                raise box["error"]
            return box["value"]
        return wrapper

    return decorate
