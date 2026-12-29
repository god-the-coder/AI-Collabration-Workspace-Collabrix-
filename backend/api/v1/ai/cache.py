"""Permission-scoped caching utilities for Collabrix AI."""

from typing import Any
from uuid import UUID

from django.core.cache import cache

from common.cache import cache_metrics

DEFAULT_INTELLIGENCE_TTL_SECONDS = 30


def intelligence_cache_key(
    user_id: UUID,
    workspace_id: UUID,
    project_id: UUID | None = None,
) -> str:
    """Build a strictly user- and workspace-scoped cache key."""
    proj_part = str(project_id) if project_id else "all"
    return f"collabrix:ai:intel:{user_id}:{workspace_id}:{proj_part}"


def get_cached_intelligence(
    user_id: UUID,
    workspace_id: UUID,
    project_id: UUID | None = None,
) -> dict[str, Any] | None:
    value = cache.get(intelligence_cache_key(user_id, workspace_id, project_id))
    if value is not None:
        cache_metrics.record_hit()
    else:
        cache_metrics.record_miss()
    return value


def set_cached_intelligence(
    user_id: UUID,
    workspace_id: UUID,
    payload: dict[str, Any],
    project_id: UUID | None = None,
    ttl: int = DEFAULT_INTELLIGENCE_TTL_SECONDS,
) -> None:
    cache.set(intelligence_cache_key(user_id, workspace_id, project_id), payload, timeout=ttl)


def invalidate_intelligence_cache(
    user_id: UUID,
    workspace_id: UUID,
    project_id: UUID | None = None,
) -> None:
    cache.delete(intelligence_cache_key(user_id, workspace_id, project_id))
    cache_metrics.record_invalidation()
