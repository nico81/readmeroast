"""Tiny in-memory per-IP rate limiter (sliding window, thread-safe).

Protects the Groq/GitHub budget from a single client hammering the endpoint.
Single-process, bounded-memory — fine for this app.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Optional


class IPRateLimiter:
    def __init__(self, limits: list[tuple[int, int]]):
        # limits: list of (max_requests, window_seconds), all enforced.
        self._limits = limits
        self._max_window = max(w for _, w in limits)
        self._hits: "defaultdict[str, deque[float]]" = defaultdict(deque)
        self._lock = threading.Lock()
        self._sweeps = 0

    def check(self, key: str) -> tuple[bool, Optional[int]]:
        """Record a hit if allowed. Returns (allowed, retry_after_seconds)."""
        now = time.time()
        with self._lock:
            dq = self._hits[key]
            cutoff = now - self._max_window
            while dq and dq[0] < cutoff:
                dq.popleft()

            for max_requests, window in self._limits:
                wstart = now - window
                in_window = [t for t in dq if t >= wstart]
                if len(in_window) >= max_requests:
                    retry = int(in_window[0] + window - now) + 1
                    return False, max(retry, 1)

            dq.append(now)
            self._maybe_sweep()
            return True, None

    def _maybe_sweep(self) -> None:
        # Occasionally drop IPs with no recent hits so the dict can't grow
        # unbounded under a spike. Cheap and rare.
        self._sweeps += 1
        if self._sweeps < 500:
            return
        self._sweeps = 0
        cutoff = time.time() - self._max_window
        for k in [k for k, d in self._hits.items() if not d or d[-1] < cutoff]:
            del self._hits[k]
