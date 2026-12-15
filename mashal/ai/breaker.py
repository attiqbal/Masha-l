"""A circuit breaker: after `threshold` failures in a row the hub stops asking the model for
`cooldown_s` seconds, and teachers write by hand meanwhile. It stops a slow or broken model
from making every teacher wait for a timeout. Process-local on purpose: no shared state."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

log = logging.getLogger(__name__)


class CircuitBreaker:
    def __init__(
        self,
        threshold: int = 3,
        cooldown_s: float = 300.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.threshold, self.cooldown_s, self._clock = threshold, cooldown_s, clock
        self._failures = 0
        self._open_until = 0.0
        self._lock = threading.Lock()

    def is_open(self) -> bool:
        return self._clock() < self._open_until

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.threshold:
                self._open_until = self._clock() + self.cooldown_s
                self._failures = 0
                log.warning("AI paused for %ss after repeated failures", self.cooldown_s)

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0


SHARED_BREAKER = CircuitBreaker()
