"""Centralized, permission-isolated caching helpers and hit-rate metrics."""

import threading
from typing import Any, Callable
from uuid import UUID

from django.core.cache import cache


class CacheMetricsRegistry:
    """Thread-safe cache hit/miss/invalidation tracker."""

    def __init__(self):
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._hits = 0
            self._misses = 0
            self._invalidations = 0

    def record_hit(self) -> None:
        with self._lock:
            self._hits += 1

    def record_miss(self) -> None:
        with self._lock:
            self._misses += 1

    def record_invalidation(self) -> None:
        with self._lock:
            self._invalidations += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            total = self._hits + self._misses
            hit_rate = round((self._hits / total) * 100.0, 2) if total else 0.0
            return {
                "hits": self._hits,
                "misses": self._misses,
                "invalidations": self._invalidations,
                "hit_rate_pct": hit_rate,
            }


cache_metrics = CacheMetricsRegistry()


def get_or_set_isolated(
    key: str,
    loader: Callable[[], Any],
    *,
    ttl: int = 30,
) -> Any:
    """Fetch from cache with metrics tracking, falling back to loader on miss."""
    cached = cache.get(key)
    if cached is not None:
        cache_metrics.record_hit()
        return cached

    cache_metrics.record_miss()
    value = loader()
    cache.set(key, value, timeout=ttl)
    return value


def invalidate_key(key: str) -> None:
    cache.delete(key)
    cache_metrics.record_invalidation()


def session_active_cache_key(session_id: UUID | str) -> str:
    return f"collabrix:auth:session:{session_id}"


def projects_summary_cache_key(user_id: UUID | str) -> str:
    return f"collabrix:projects:summary:{user_id}"


def invalidate_projects_summary(user_id: UUID | str) -> None:
    invalidate_key(projects_summary_cache_key(user_id))
