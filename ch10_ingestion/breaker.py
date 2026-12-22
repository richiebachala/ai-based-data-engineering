"""ch10_ingestion/breaker.py: stop calling a service that is down."""
import time


class Open(Exception):
    """The breaker is open: the call was not attempted."""


class Breaker:
    def __init__(self, faults: int = 3, cooldown: float = 30.0):
        self.faults, self.cooldown = faults, cooldown
        self.count, self.opened_at = 0, None

    def call(self, fn, *args, **kwargs):
        if self.opened_at is not None:
            if time.monotonic() - self.opened_at < self.cooldown:
                raise Open("breaker open")
            self.opened_at = None        # half-open: one probe
        try:
            result = fn(*args, **kwargs)
        except Exception:
            self.count += 1
            if self.count >= self.faults:
                self.opened_at = time.monotonic()
            raise
        self.count = 0
        return result
