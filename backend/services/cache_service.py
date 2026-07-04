"""
services/cache_service.py — Civic Planner AI
=============================================================
In-memory TTL cache for OSM API responses.

Uses an OrderedDict to implement LRU eviction when the cache
exceeds ``max_entries``.  Thread-safe via a simple lock.

This avoids hammering Nominatim / Overpass for repeated queries
at the same coordinates while keeping the implementation
dependency-free (no Redis required for a single-instance deploy).
=============================================================
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict
from typing import Any, Optional

logger = logging.getLogger(__name__)


class CacheService:
    """Simple in-memory TTL + LRU cache."""

    def __init__(self, ttl_seconds: int = 3600, max_entries: int = 500) -> None:
        self._ttl = ttl_seconds
        self._max = max_entries
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()

    # -----------------------------------------------------------------
    # Public interface
    # -----------------------------------------------------------------

    def get(self, key: str) -> Optional[Any]:
        """Return cached value or None if missing / expired."""
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            ts, value = entry
            if time.monotonic() - ts > self._ttl:
                del self._store[key]
                logger.debug("Cache EXPIRED  key=%s", key)
                return None
            # Move to end (most recently used).
            self._store.move_to_end(key)
            logger.debug("Cache HIT      key=%s", key)
            return value

    def set(self, key: str, value: Any) -> None:
        """Store a value, evicting the oldest entry if over capacity."""
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (time.monotonic(), value)
            while len(self._store) > self._max:
                evicted_key, _ = self._store.popitem(last=False)
                logger.debug("Cache EVICT    key=%s", evicted_key)
            logger.debug("Cache SET      key=%s", key)

    def invalidate(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
            logger.info("Cache cleared")

    @property
    def size(self) -> int:
        return len(self._store)


# Singleton instance — configured by app factory.
_cache: Optional[CacheService] = None


def get_cache() -> CacheService:
    """Return the module-level cache singleton."""
    global _cache  # noqa: PLW0603
    if _cache is None:
        _cache = CacheService()
    return _cache


def init_cache(ttl: int = 3600, max_entries: int = 500) -> CacheService:
    """Create / replace the cache singleton with the given settings."""
    global _cache  # noqa: PLW0603
    _cache = CacheService(ttl_seconds=ttl, max_entries=max_entries)
    logger.info("CacheService initialized  ttl=%ds  max=%d", ttl, max_entries)
    return _cache
