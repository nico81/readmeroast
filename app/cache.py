"""Tiny in-memory TTL + LRU cache for roast results.

Keeps repeat requests (same repo + knob levels) from re-hitting Groq and GitHub,
which matters on Groq's free tier (12k tokens/minute). No external store — a
bounded dict is plenty for a single-process app.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Any, Optional


class TTLCache:
    def __init__(self, max_entries: int = 256, ttl_seconds: float = 24 * 3600):
        self._data: "OrderedDict[Any, tuple[float, Any]]" = OrderedDict()
        self._max = max_entries
        self._ttl = ttl_seconds
        self._lock = threading.Lock()

    def get(self, key: Any) -> Optional[Any]:
        now = time.time()
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            expires_at, value = item
            if expires_at < now:
                del self._data[key]
                return None
            self._data.move_to_end(key)  # mark most-recently-used
            return value

    def set(self, key: Any, value: Any) -> None:
        with self._lock:
            self._data[key] = (time.time() + self._ttl, value)
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)  # evict least-recently-used

    def __len__(self) -> int:
        return len(self._data)
