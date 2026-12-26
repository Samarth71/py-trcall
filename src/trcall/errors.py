class TrcallError(Exception):
    """Base class for all trcall errors."""


class TimeoutExceeded(TrcallError, TimeoutError):
    pass


class CircuitOpen(TrcallError):
    pass


class RateLimited(TrcallError):
    pass


class BulkheadFull(TrcallError):
    pass


class ReplayMiss(TrcallError):
    pass


class ReplayedError(TrcallError):
    pass
