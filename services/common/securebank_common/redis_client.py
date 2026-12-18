"""Redis adapter with an in-process store for single-process tests.

The in-process store is not shared across operating-system processes.
Local and composed environments use a real Redis URL.
"""

from __future__ import annotations

import threading
import time

import redis


class MemoryRedis:
    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float | None]] = {}
        self._lock = threading.RLock()

    def _live(self, key: str) -> tuple[str, float | None] | None:
        item = self._data.get(key)
        if item is None:
            return None
        value, exp = item
        if exp is not None and time.time() > exp:
            self._data.pop(key, None)
            return None
        return value, exp

    def ping(self) -> bool:
        return True

    def get(self, key: str) -> str | None:
        with self._lock:
            item = self._live(key)
            return item[0] if item else None

    def set(self, key: str, value: str, ex: int | None = None, nx: bool = False):
        with self._lock:
            if nx and self._live(key) is not None:
                return False
            exp = time.time() + ex if ex else None
            self._data[key] = (str(value), exp)
            return True

    def delete(self, *keys: str) -> int:
        with self._lock:
            removed = 0
            for key in keys:
                if key in self._data:
                    del self._data[key]
                    removed += 1
            return removed

    def incr(self, key: str) -> int:
        with self._lock:
            item = self._live(key)
            current = int(item[0]) if item else 0
            exp = item[1] if item else None
            current += 1
            self._data[key] = (str(current), exp)
            return current

    def expire(self, key: str, seconds: int) -> bool:
        with self._lock:
            item = self._live(key)
            if item is None:
                return False
            self._data[key] = (item[0], time.time() + seconds)
            return True

    def ttl(self, key: str) -> int:
        with self._lock:
            item = self._live(key)
            if item is None:
                return -2
            if item[1] is None:
                return -1
            return max(0, int(item[1] - time.time()))


def build_redis(url: str, shared: MemoryRedis | None = None):
    if shared is not None:
        return shared
    if not url or url == "memory":
        return MemoryRedis()
    return redis.Redis.from_url(url, decode_responses=True)


def rate_limit(store, key: str, limit: int, window_seconds: int) -> int:
    """Increment a window counter. Returns the current count."""
    current = int(store.incr(key))
    if current == 1:
        store.expire(key, window_seconds)
    return current
