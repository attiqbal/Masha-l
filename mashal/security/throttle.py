"""Slow down PIN guessing from one device, whichever teacher it tries.

The per-teacher lock-out (mashal.core.auth) stops guessing one teacher's PIN. This stops one
tablet trying a few PINs against every teacher in turn. It is kept in memory: a restart clears
it, which is fine because the per-teacher counts are in the database.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

WINDOW_S = 15 * 60
MAX_FAILURES = 20
# Devices remembered at once; checking an address never adds it (only a failure does).
MAX_DEVICES = 10_000


class SignInThrottle:
    def __init__(self, max_failures: int = MAX_FAILURES, window_s: int = WINDOW_S) -> None:
        self.max_failures = max_failures
        self.window_s = window_s
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _trim(self, key: str, now: float) -> deque[float]:
        q = self._failures.get(key)
        if q is None:
            return deque()
        while q and now - q[0] > self.window_s:
            q.popleft()
        if not q:
            del self._failures[key]
        return q

    def blocked(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            return len(self._trim(key, now)) >= self.max_failures

    def failed(self, key: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            self._trim(key, now)
            if key not in self._failures and len(self._failures) >= MAX_DEVICES:
                # Many addresses at once (IPv6 privacy addresses, a scan): forget the oldest.
                oldest = min(self._failures, key=lambda k: self._failures[k][-1])
                del self._failures[oldest]
            self._failures[key].append(now)

    def succeeded(self, key: str) -> None:
        """A right PIN does not wipe the device's failures. Otherwise a teacher who knows their
        own PIN (or a pupil who saw it) could guess 19 times at a colleague's PIN, sign in as
        themselves, and start again."""


def client_key(request) -> str:  # type: ignore[no-untyped-def]
    """The device's address on the school Wi-Fi. The hub runs without a proxy
    (proxy_headers=False), so forwarded headers are never trusted."""
    return request.client.host if request.client else "unknown"


def for_app(app) -> SignInThrottle:  # type: ignore[no-untyped-def]
    throttle = getattr(app.state, "signin_throttle", None)
    if throttle is None:
        throttle = SignInThrottle()
        app.state.signin_throttle = throttle
    return throttle
