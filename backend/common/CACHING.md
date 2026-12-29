# Collabrix Caching Architecture

## 1. Two-Layer Strategy
- **Frontend Server-State Cache:** `@tanstack/react-query` (`frontend/src/lib/queryClient.js`) deduplicates concurrent requests and caches read queries (`staleTime: 30s`, `gcTime: 5m`) with automatic invalidation on mutations (`useNotificationsQuery`, `useTasksQuery`, `useProjectsQuery`, `useActivityQuery`).
- **Backend Cache:** Django `CACHES['default']` (`backend/config/settings/base.py`) uses `django.core.cache.backends.redis.RedisCache` (`REDIS_URL`) in production/Redis environments, falling back to `LocMemCache` when `USE_IN_MEMORY_CHANNEL_LAYER=True` or `REDIS_URL` is unset.

## 2. What Is Cached (Strictly Isolated Keys & Short TTLs)
| Target | Key Pattern | TTL | Invalidation |
| --- | --- | --- | --- |
| Active JWT Session | `collabrix:auth:session:<session_id>` | 30s | TTL expiry / session revocation |
| User Projects Summary | `collabrix:projects:summary:<user_id>` | 30s | `NewProjectService.create_project`, `ProjectDetailService.set_archived` |
| AI Intelligence Summary | `collabrix:ai:intel:<user_id>:<ws_id>:<project_id>` | 30s | `invalidate_intelligence_cache(...)` (checked only *after* `_authorize`) |

## 3. What Is Deliberately NOT Cached
- Real-time chat messages, WebSocket presence leases, and typing indicators.
- Mutable single-task or comment detail payloads where immediate consistency is expected.
- Any shared cross-user or cross-workspace cache keys (all keys include `user_id` or `session_id`).

## 4. Observability
- `common.cache.cache_metrics` (`CacheMetricsRegistry`) tracks `hits`, `misses`, `invalidations`, and `hit_rate_pct`, exposed via `GET /api/v1/ai/metrics/` under `cache`.
