"""trcall: make unreliable calls reliable. Zero dependencies."""
from .errors import (BulkheadFull, CircuitOpen, RateLimited, ReplayedError, ReplayMiss,
                     TimeoutExceeded, TrcallError)
from .replay.timemachine import TimeMachine
from .resilience.breaker import CircuitBreaker
from .resilience.bulkhead import bulkhead
from .resilience.cache import cache
from .resilience.fallback import fallback
from .resilience.guard import Stats, guard
from .resilience.ratelimit import RateLimiter
from .resilience.retry import retry
from .resilience.timeout import timeout

__version__ = "0.6.0"
__all__ = ["retry", "timeout", "CircuitBreaker", "RateLimiter", "cache", "fallback",
           "bulkhead", "guard", "Stats", "TimeMachine", "TrcallError", "TimeoutExceeded",
           "CircuitOpen", "RateLimited", "BulkheadFull", "ReplayMiss", "ReplayedError"]

from .chaos.explorer import Report, explore

__all__ += ["explore", "Report"]

from .resilience.heal import heal

__all__ += ["heal"]
