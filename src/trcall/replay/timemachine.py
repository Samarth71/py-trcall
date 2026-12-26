"""Record real calls once, replay them later without touching the real service."""
import builtins
import functools
import json
import os
import tempfile
import threading

from .._utils import is_async
from ..errors import ReplayMiss, ReplayedError


class TimeMachine:
    """Record and replay function calls, including the errors they raised.

    mode="record": call for real and start a fresh tape.
    mode="replay": never call for real; unknown calls raise ReplayMiss.
    mode="auto":   replay if known, otherwise call and record.

    Arguments and results must be JSON data. The tape stores them as plain
    text, so never record passwords, tokens or personal data.
    """

    def __init__(self, path, mode="auto"):
        if mode not in ("record", "replay", "auto"):
            raise ValueError("mode must be record, replay or auto")
        self.path = os.fspath(path)
        self.mode = mode
        self._lock = threading.Lock()
        self._played = {}
        self._tape = {}
        if mode != "record" and os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                self._tape = json.load(f)

    @staticmethod
    def _encode(value):
        text = json.dumps(value, sort_keys=True, allow_nan=False)
        if json.loads(text) != value:
            raise TypeError("value changes in JSON (tuple or non-string dict key)")
        return text

    @classmethod
    def _safe_args(cls, exc):
        try:
            cls._encode(list(exc.args))
        except (TypeError, ValueError):
            return None
        return list(exc.args)

    def _lookup(self, key):
        with self._lock:
            events = self._tape.get(key)
            if self.mode == "record" or not events:
                if self.mode == "replay":
                    raise ReplayMiss(f"not on tape: {key}")
                return None
            index = self._played.get(key, 0)
            self._played[key] = index + 1
            # after the last recording, keep repeating it
            return events[min(index, len(events) - 1)]

    def _save(self, key, event):
        with self._lock:
            self._tape.setdefault(key, []).append(event)
            self._played[key] = len(self._tape[key])
            folder = os.path.dirname(os.path.abspath(self.path))
            handle, temp = tempfile.mkstemp(dir=folder, suffix=".tmp")
            with open(handle, "w", encoding="utf-8") as f:
                json.dump(self._tape, f, indent=2)
            os.replace(temp, self.path)  # atomic: no half-written tape

    @staticmethod
    def _play(event):
        if "error" not in event:
            return json.loads(event["value"])
        name, message = event["error"], event["message"]
        kind = getattr(builtins, name, None)
        if isinstance(kind, type) and issubclass(kind, Exception):
            try:
                args = event.get("args")
                error = kind(*args) if args is not None else kind(message)
            except TypeError:
                error = ReplayedError(f"{name}: {message}")
        else:
            error = ReplayedError(f"{name}: {message}")
        raise error

    def __call__(self, func):
        def key_for(args, kwargs):
            return f"{func.__module__}.{func.__qualname__} {self._encode([list(args), kwargs])}"

        def failed(key, exc):
            self._save(key, {"error": type(exc).__name__, "message": str(exc),
                             "args": self._safe_args(exc)})

        if is_async(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                key = key_for(args, kwargs)
                event = self._lookup(key)
                if event is not None:
                    return self._play(event)
                try:
                    result = await func(*args, **kwargs)
                except Exception as exc:
                    failed(key, exc)
                    raise
                self._save(key, {"value": self._encode(result)})
                return result
            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            key = key_for(args, kwargs)
            event = self._lookup(key)
            if event is not None:
                return self._play(event)
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                failed(key, exc)
                raise
            self._save(key, {"value": self._encode(result)})
            return result
        return wrapper
