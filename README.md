# py-trcall

**Make unreliable calls reliable, then replay them offline.**

APIs time out, databases drop connections and services go down. `py-trcall` wraps
any Python function with production-style protections using one decorator.
No dependencies. Sync and async. Python 3.9+.

```bash
pip install py-trcall
```

## Quick start

```python
from trcall import guard

@guard(retries=2, delay=0.1, seconds=5, default="unavailable")
def fetch():
    raise ConnectionError("server is down")

print(fetch())                  # unavailable
print(fetch.stats.as_dict())    # {'calls': 1, 'errors': 1, ...}
```

## Features

| Tool | What it does |
|---|---|
| `guard` | All protections in one decorator, with call statistics |
| `retry` | Exponential backoff with jitter |
| `timeout` | Stop waiting for slow calls |
| `CircuitBreaker` | Stop calling a service that keeps failing |
| `RateLimiter` | Token bucket rate limiting |
| `bulkhead` | Limit how many calls run at once |
| `cache` | Time-limited LRU cache; concurrent misses share one call |
| `fallback` | Return a safe value instead of raising |
| `TimeMachine` | Record real calls and replay them offline |
| `explore` | Run your code under every failure combination |
| `heal` | Run your repair function, then retry |
| `trcall` command | Retry any terminal command |

## How `guard` works

A call passes through these layers. Each one is active only if you configure it.

```
stats -> default -> cache -> retry -> breaker -> rate limit -> bulkhead -> timeout -> your function
```

## Time Machine

Record a real response once. Replay it in tests without any network.

```python
from trcall import TimeMachine

@TimeMachine("tape.json")
def get_user(user_id):
    return {"id": user_id, "name": "Asha"}   # your real API call

get_user(1)   # first run: calls and records
get_user(1)   # afterwards: replayed from the tape
```

Errors are recorded and replayed too.

## Chaos Explorer: test every failure path

Instead of guessing which failure will break your code, try them all.

```python
from trcall import explore, retry

def scenario(chaos):
    fetch = retry(2, delay=0)(chaos(lambda: "data"))   # fake dependency
    assert fetch() == "data"

print(explore(scenario, max_faults=2))
```

The report lists the exact failure sequences that break the scenario. Here two
failures in a row beat two attempts. Use fake dependencies, because the scenario
runs many times. It supports synchronous, deterministic code.

## Self-healing calls

Tell `heal` how to repair a known problem. It runs the fix and calls again.

```python
from trcall import heal

session = {}

def login(error):
    session["token"] = "fresh-token"

@heal({KeyError: login})
def get_data():
    return session["token"]

print(get_data())   # fresh-token
```

It runs only the fixes you write. It does not change your source code.

## Terminal

```bash
trcall -r 3 -t 10 -- curl -f https://example.com
```

## Performance

Approximate overhead per successful call (Python 3.12, one development machine):

| Setup | Time |
|---|---|
| `guard()` | 0.4 µs |
| retry + circuit breaker | 1 µs |
| cache hit | 1.5 µs |
| sync timeout (starts a thread) | 19 µs |

For network calls that take milliseconds, this cost is very small.

## Good to know

- Retry only operations that are safe to repeat.
- Cache, limits and circuit state are kept per process.
- A timed-out sync function may keep running in its thread.
- Tapes are plain text. Never record secrets or personal data.

## License

MIT
