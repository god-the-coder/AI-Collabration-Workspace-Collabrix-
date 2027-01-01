# Collabrix: AI Engineering Handoff

> **Snapshot:** 2026-12-29. Treat this file and the source tree as the working
> truth. The product PDFs define the intended product; the root README is
> useful background but is partly aspirational and has drifted from the routes
> and files currently present.

## Change log (AI implementation work)

- **2027-01-01 — `feat(auth): add Google and GitHub OAuth login alongside email/password auth`.**
  - Added `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `GITHUB_OAUTH_CLIENT_ID`, and `GITHUB_OAUTH_CLIENT_SECRET` settings in `backend/config/settings/base.py`.
  - Added `OAuthService` in `backend/api/v1/accounts/oauth.py` (stdlib `urllib.request`, signed `TimestampSigner` CSRF `state`, Google OpenID Connect userinfo, and GitHub `/user` + `/user/emails` primary verified email lookup) and `AuthService.get_or_create_oauth_user` in `backend/api/v1/accounts/services.py` (also defaulting `user_agent` to `""` in `create_session`).
  - Added `GET /api/v1/auth/oauth/<provider>/url/` and `POST /api/v1/auth/oauth/<provider>/callback/` in `backend/api/v1/accounts/views.py`, `urls.py`, and `serializers.py` issuing the existing HttpOnly JWT cookies and `SessionsModel` sessions.
  - Added `getOAuthUrl` / `oauthCallback` in `frontend/src/services/auth/authService.js`, shared `OAuthButtons.jsx` wired into `Login.jsx` and `Register.jsx`, and `OAuthCallback.jsx` at `/oauth/:provider/callback` in `AppRoute.jsx`.
  - Added `OAuthLoginTests` in `backend/apps/accounts/tests.py` (`11/11` passing).
- **2027-01-01 — `feat(chat): render sent messages optimistically before API response`.**
  - Updated `sendMessage` in `frontend/src/store/chatStore.js` to append an optimistic message immediately (with rollback on error and deduplicated replacement on API/WebSocket confirmation).
  - Updated `MessageComposer` and `MessageRow` in `frontend/src/pages/chats/Chats.jsx` to clear the input immediately, avoid locking the composer while sending, restore the draft if sending fails, and show a subtle `Sending...` state on pending messages.
- **2027-01-01 — `fix(workspaces): return pending invitation user details and validate invited user exists`.**
  - Updated `InvitationService.invite_member` in `backend/api/v1/workspaces/services.py` to require an existing `UserModel` matching the invited email (`ValidationError("User does not exist.")` when absent).
  - Updated `WorkspaceMembersService.get_members_data`, `PendingInvitationSerializer`, and `WorkspaceDetailMembersAPIView` to include `pending_invitations` with `user_id`, `username`, `first_name`, `last_name`, `email`, `avatar`, `initials`, `role`, and timestamps.
  - Updated `frontend/src/pages/Workspaces/WorkspaceMembers.jsx` so both the `Pending` filter tab and the `Pending Invitations` section render pending invites with the user's name and clickable `<Avatar />`.
  - Added tests in `backend/api/v1/workspaces/tests.py` (`2/2` passing).
- **2026-12-30 — `test(profiles): verify teammate profile feature end-to-end (Phase 5)`.**
  - Verified backend permission & scoping suite (`api.v1.profiles.tests`: `5/5` passing), frontend unit suite (`node --test src/lib/*.test.js`: `14/14` passing), ESLint on profile/avatar/route modules (`0` errors), and Vite production build (`✓ built in 8.76s`).
- **2026-12-30 — `feat(profiles): wire clickable user avatars across members, tasks, comments, and chat (Phase 4)`.**
  - Wired `<Avatar userId={...} />` / `getUserProfilePath` links (with `stopPropagation`) in `WorkspaceMembers.jsx`, `ProjectMembers.jsx`, `AddProjectMembersModal.jsx`, `ProjectTasks.jsx`, `Tasks.jsx`, `TaskDetailsDrawer.jsx` (assignee & comments), and `Chats.jsx` (message sender).
- **2026-12-30 — `feat(avatar): add clickable userId profile navigation to Avatar (Phase 3)`.**
  - Added `getUserProfilePath(userId, currentUserId)` in `frontend/src/lib/profileRoute.js` with unit tests in `frontend/src/lib/profileRoute.test.js`.
  - Updated `frontend/src/components/common/Avatar.jsx` to accept `userId`, `onClick`, and `stopPropagation` (default `true`), rendering an accessible `<Link>` to `/profile/:userId` (or `/profile` for self) with hover/focus-visible ring while keeping non-user avatars static.
- **2026-12-30 — `feat(profiles): add /profile/:userId route and dual-mode Profile page (Phase 2)`.**
  - Added `getMyProfile` and `getUserProfile(userId)` in `frontend/src/api/profile.api.js` and `queryKeys.profiles` in `frontend/src/lib/queryClient.js`.
  - Added `<Route path="/profile/:userId" element={<Profile />} />` in `frontend/src/routes/AppRoute.jsx`.
  - Updated `frontend/src/pages/Profile/Profile.jsx` to support viewing another user's profile via TanStack Query (`403`/`404` states, loading skeletons, Back button, shared workspace/project labels, bio & formatted `date_joined`, and `getMediaUrl` avatar rendering).
- **2026-12-30 — `feat(profiles): add permission-scoped teammate profile endpoint (Phase 1)`.**
  - Added `GET /api/v1/profiles/<uuid:user_id>/` (`UserProfilePageAPIView`) in `backend/api/v1/profiles/urls.py` and `views.py`.
  - Added `ProfilePageService.get_user_profile_data` in `backend/api/v1/profiles/services.py` to enforce shared-workspace membership (`403` otherwise) and scope workspaces, projects, task counts, and recent activity strictly to resources shared with the viewer.
  - Added `TeammateProfileSerializer` in `backend/api/v1/profiles/serializers.py` and unit tests in `backend/api/v1/profiles/tests.py` (`5/5` passing).
- **2026-12-30 — `fix(navbar): replace static GN profile avatar with dynamic user initials and avatar`.**
  - Replaced hardcoded `CURRENT_USER` in `frontend/src/components/common/Navbar.jsx` with `useAuthStore` user data, deriving initials from `username` (`getUserInitials`) and rendering the user's avatar image when present.
- **2026-12-30 — `fix(search): apply category filter to empty-query command palette items`.**
  - Updated `frontend/src/components/common/GlobalSearchModal.jsx` so switching category tabs (`All`, `Tasks`, `Projects`, `Workspaces`, `People`) filters recent/quick-navigation items and resets `activeIndex`.
- **2026-12-30 — `feat(workspaces): wire live AI Workspace Summary to intelligence endpoint`.**
  - Replaced hardcoded `AI_INSIGHTS` and dead `#` link in `frontend/src/pages/Workspaces/WorkspaceOverview.jsx` with live `getWorkspaceIntelligenceSummary` data (narrative, task/overdue/unassigned counts, risks, recommendations, Refresh control, and `<NavLink to="/ai-assistant" state={{ workspaceId }}>`).
- **2026-12-30 — `fix(ai): fall back to workspace projects/tasks/members and stop over-blocking real-time AI answers`.**
  - Updated `ContextRetriever.retrieve` in `backend/api/v1/ai/context/retriever.py` to fall back to fetching `projects`, `tasks`, and `members` whenever all keyword-selected sources return empty.
  - Updated `BasicAIAssistant._is_context_insufficient` in `backend/api/v1/ai/assistant.py` so `GENERAL_QUESTION`, `ACTIVITY_SUMMARY`, `TEAM_WORKLOAD`, and `WORKSPACE_OVERVIEW` reach the live AI provider using workspace context instead of returning the static insufficient-data message.
  - Added regression test `test_general_question_reaches_ai_provider_even_when_tasks_empty` in `backend/api/v1/ai/tests.py` (`42/42` passing).
- **2026-12-30 — `fix(nav): wire clickable breadcrumb links in WorkSpaceLayout and Tasks`.**
  - Replaced static `<span>` breadcrumbs in `frontend/src/components/layout/WorkSpaceLayout.jsx` with accessible `<Link>` elements to `/workspaces` and `/workspaces/:workspaceId`.
  - Preserved `workspaceId` / `projectId` in `frontend/src/pages/Tasks/Tasks.jsx` and wired clickable `<Link>` badges (with `e.stopPropagation()`) to `/workspaces/:workspaceId` and `/projects/:projectId`.
- **2026-12-30 — `fix(realtime): replace invalid queryKeys.dashboard/tasks.all references in useRealtimeSync`.**
  - Added `queryKeys.tasks.all` in `frontend/src/lib/queryClient.js` and replaced non-existent `queryKeys.dashboard.all` with `queryKeys.activity.me(1)` and `queryKeys.tasks.global` in `frontend/src/hooks/useRealtimeSync.js`.
- **2026-12-30 — `fix(workspaces): persist and return workspace logo/avatar on workspace creation`.**
  - Updated `createWS` in `frontend/src/api/workspace.api.js` to send `multipart/form-data` when a `logo` `File` is attached, and updated `frontend/src/pages/Workspaces/CreateWorkspaceModal.jsx` to include the selected `logo`.
  - Updated `WorkspaceService.create_workspace` in `backend/api/v1/workspaces/services.py` to persist uploaded `logo` files and `CreateWorkspaceResponseSerializer` in `backend/api/v1/workspaces/serializers.py` to return the `logo` URL.
  - Added `test_create_workspace_with_logo_returns_logo_url` in `backend/api/v1/test_e2e_workflows.py`.
- **2026-12-30 — `test(qa): add E2E workflow tests, structured logging, and fix RAG search import`.**
  - Fixed missing `VectorRetriever` import in `backend/api/v1/ai/views.py` uncovered by full-suite `KnowledgeSearchAPIView` testing.
  - Upgraded `backend/common/exceptions/handlers.py` (`collabrix.exceptions` unhandled exception logging) and `backend/common/middleware/request_logger.py` (`collabrix.requests` structured logging with `duration_ms` and `>= 500ms` slow-request warnings).
  - Added end-to-end API workflow test in `backend/api/v1/test_e2e_workflows.py` covering workspace, project, task, comment, global search, file upload/download, and notification pagination.
  - Verified full backend suite (`98/98` tests passing), full frontend unit suite (`13/13` tests passing), and Vite production build (`✓ built in 33.92s`).
- **2026-12-29 — `feat(a11y): add mobile navigation drawer, skip link, focus-visible ring, and reduced-motion`.**
  - Added `:focus-visible` indicator and `@media (prefers-reduced-motion: reduce)` rules in `frontend/src/index.css`.
  - Added "Skip to main content" link (`#main-content`) and responsive `p-4 sm:p-6` main padding in `frontend/src/components/layout/DashboardLayout.jsx`.
  - Added mobile navigation hamburger & mobile search trigger in `frontend/src/components/common/Navbar.jsx`, plus a slide-over mobile navigation drawer with Escape/backdrop dismissal in `frontend/src/components/common/Sidebar.jsx`.
- **2026-12-29 — `feat(onboarding): add guided onboarding checklist, quick tour, and skip/resume state`.**
  - Added `frontend/src/lib/onboarding.js` (`ONBOARDING_STEPS`, `readOnboardingState`, `writeOnboardingState`, `mergeAutoCompletedSteps`) with per-user persistence and automatic progress detection from existing projects/tasks.
  - Added `frontend/src/components/onboarding/OnboardingGuide.jsx` using Phase 14 UI primitives (`Card`, `Badge`, `Button`, `Modal`) with a skippable/resumable checklist and "Quick Tour" walkthrough modal, wired into `frontend/src/pages/Dashboard/Dashboard.jsx`.
  - Added `frontend/src/lib/onboarding.test.js` (`node --test`).
- **2026-12-29 — `feat(nav): add command palette quick actions, keyboard chords, and recent history`.**
  - Added `frontend/src/lib/navigationHistory.js` (`recordRecentItem`, `getRecentItems`, `QUICK_NAV_COMMANDS`) and `frontend/src/hooks/useKeyboardShortcuts.js` (`g d`/`w`/`p`/`t`/`c`/`a`/`n`/`s` non-conflicting navigation chords mounted in `DashboardLayout.jsx`).
  - Upgraded `frontend/src/components/common/GlobalSearchModal.jsx` (`⌘K` / `Ctrl+K`) with Recent & Quick Navigation command palette items when search input is empty.
  - Fixed active-route icon highlighting in `frontend/src/components/common/Sidebar.jsx` and added a Recent quick-jump section populated by `WorkSpaceLayout.jsx` and `ProjectLayout.jsx`.
  - Added `frontend/src/lib/navigationHistory.test.js` (`node --test`).
- **2026-12-29 — `feat(ui): establish design tokens and reusable UI component library`.**
  - Added CSS custom properties for light/dark themes in `frontend/src/index.css` and shared JS tokens + `cn()` helper in `frontend/src/lib/designTokens.js`.
  - Implemented `Button.jsx`, `Card.jsx`, `Badge.jsx`, `Modal.jsx`, `Spinner.jsx` (`Spinner`, `ErrorState`, `EmptyState`), `PageHeader.jsx` (`PageContainer`, `PageHeader`), and barrel `frontend/src/components/ui/index.js`.
  - Refactored `frontend/src/pages/Notifications/Notifications.jsx` to adopt `PageContainer`, `PageHeader`, `Button`, and `ErrorState`.
  - Added `frontend/src/lib/designTokens.test.js` (`node --test`).
- **2026-12-29 — `feat(files): add checksum deduplication, streaming download, storage cleanup, and upload progress`.**
  - Added `checksum` (`SHA-256` in 64KB chunks) to `apps.files.models.File` (`files/0005_file_checksum`) for workspace-scoped duplicate-upload prevention, plus `BLOCKED_EXTENSIONS` security validation in `FileUploadSerializer`.
  - Added permission-gated streaming download `GET /api/v1/files/<file_id>/download/` (`FileDownloadAPIView` using `FileResponse`) and background storage cleanup (`_cleanup_deleted_file_storage`) on `delete_file`.
  - Added `frontend/src/lib/fileValidation.js`, upload progress (`onUploadProgress`) + `getFileDownloadUrl` in `frontend/src/api/file.api.js`, and progress bar, retry button, and lazy image previews in `frontend/src/pages/Workspaces/WorkspaceFiles.jsx`.
  - Added backend (`backend/api/v1/files/tests.py`) and frontend (`frontend/src/lib/fileValidation.test.js`) tests.
- **2026-12-29 — `feat(notifications): add preference filtering, grouping, real-time sync, and navigation`.**
  - Added `broadcast_notification_event` in `backend/api/v1/communications/realtime.py` and wired real-time `notification.created` / `notification.updated` / `notification.cleared` broadcasts into `backend/api/v1/notifications/services.py` for multi-session unread/read synchronization.
  - Added `UserSettingsModel` preference enforcement (`inapp_tasks`, `inapp_projects`, `inapp_workspaces`, `inapp_mentions`) and 10-minute unread notification grouping (`_create_or_group_notification`) in `NotificationService`.
  - Exposed `workspace_id` in `NotificationSerializer`, added `getNotificationRoute` in `frontend/src/lib/notificationRoute.js` (re-exported by `frontend/src/utils/notifications.js`), wired `notification.*` query invalidation into `frontend/src/hooks/useRealtimeSync.js`, and added click-to-navigate on `frontend/src/pages/Notifications/Notifications.jsx`.
  - Added multi-session WebSocket + preference + grouping tests (`backend/api/v1/notifications/tests.py`) and route unit tests (`frontend/src/lib/notificationRoute.test.js`).
- **2026-12-29 — `feat(jobs): add Redis-backed background task queue, job status API, and async workflows`.**
  - Added `backend/common/tasks.py` (`enqueue_task`, `retry_task`, `get_task_status`, `get_queue_metrics`, `@register_task`) using a bounded `ThreadPoolExecutor` + Redis/cache state tracking, idempotency locking, exponential retries, per-task timeouts, and worker DB connection cleanup (`connections.close_all()`).
  - Added `GET /api/v1/jobs/<job_id>/`, `POST /api/v1/jobs/<job_id>/retry/`, and `GET /api/v1/jobs/metrics/` in `backend/api/v1/jobs/` with strict owner isolation.
  - Offloaded password reset email delivery (`backend/api/v1/accounts/services.py`) and opt-in `?async=true` knowledge document ingestion (`backend/api/v1/ai/views.py`, returning `202 Accepted` with `job_id`).
  - Added `frontend/src/api/jobs.api.js` and `frontend/src/hooks/useBackgroundJob.js` for polling with `AbortController` cancellation, toast feedback, and retry.
  - Added `backend/api/v1/jobs/tests.py` (retries, idempotency, timeouts, 20-job burst workload benchmark: `avg_duration_ms: 22.57`).
- **2026-12-29 — `feat(realtime): synchronize task, project, and comment updates over shared WebSocket`.**
  - Added `event_id` + `timestamp` to `broadcast_message_event` and added `broadcast_workspace_event` in `backend/api/v1/communications/realtime.py` (with `workspace_event` handler in `ChatConsumer`).
  - Wired `task.created`, `task.updated`, `task.deleted`, `comment.created`, `comment.updated`, `comment.deleted`, and `project.created` broadcasts into `backend/api/v1/tasks/services.py` and `backend/api/v1/projects/services.py`.
  - Added `frontend/src/lib/realtimeDedup.js` (`computeBackoffDelay` with jitter + `createEventDeduplicator` for `event_id` dedup and monotonic timestamp ordering) and upgraded `frontend/src/api/chatSocket.js` with `getSharedRealtimeClient()` ref-counted singleton + `online` fast-reconnect.
  - Added `frontend/src/hooks/useRealtimeSync.js` mounted in `DashboardLayout.jsx`, migrated `Chats.jsx` to the shared socket client, and wired live task/comment refresh into `TaskDetailsDrawer.jsx`.
  - Added `backend/api/v1/communications/test_realtime_sync.py` (multi-user WebSocket test) and `frontend/src/lib/realtimeDedup.test.js`.
- **2026-12-29 — `feat(search): implement global search, notification pagination, and DB search indexes`.**
  - Added DB indexes (`task_ws_updated_idx`, `task_title_idx`, `proj_ws_updated_idx`, `proj_name_idx`, `ws_name_idx`) via migrations `tasks/0004`, `projects/0005`, `workspaces/0002`.
  - Added `GET /api/v1/search/` (`backend/api/v1/search/`) with strict workspace-membership isolation, category filtering (`all`, `workspaces`, `projects`, `tasks`, `users`), `limit`/`has_more` slicing, and `.only()`/`.select_related()` payload optimization (`22.08 ms` across 400+ tasks).
  - Added server-side pagination (`page`, `page_size`), `unread` filter, and `q` search to `GET /api/v1/notifications/` while preserving backward compatibility.
  - Wired `GlobalSearchModal` (`⌘K` / `Ctrl+K`, 250ms debounce, `AbortController` cancellation, category filters, keyboard navigation, loading/empty/error states) into `frontend/src/components/common/Navbar.jsx` via `frontend/src/api/search.api.js` and `frontend/src/lib/searchHelpers.js`.
  - Added backend (`backend/api/v1/search/tests.py`) and frontend (`frontend/src/lib/searchHelpers.test.js`) tests.
- **2026-12-29 — `feat(frontend): standardize form validation, draft persistence, and debounced autosave`.**
  - Added `frontend/src/lib/formUtils.js` with reusable validators (`validateRequired`, `validateMinLength`, `validateMaxLength`, `validateEmail`, `validateSlug`, `runValidators`), `extractFieldErrors`, and `localStorage` draft persistence/conflict helpers (`readDraft`, `writeDraft`, `clearDraft`, `isDraftStale`, `isDraftDifferent`).
  - Added `frontend/src/hooks/useUnsavedChangesWarning.js` (`beforeunload` guard) and `frontend/src/hooks/useAutosaveDraft.js` (debounced local draft + backend autosave with `saving`/`saved`/`error`/`conflict` states and safe retry).
  - Implemented reusable UI components (`FormField`, `TextInput`, `TextArea`, `SaveStatusBadge`, `DraftRestoreBanner`) in `frontend/src/components/ui/Input.jsx`.
  - Wired debounced autosave, stale-draft conflict detection, draft restoration, and comment draft persistence into `frontend/src/pages/Tasks/TaskDetailsDrawer.jsx`.
  - Wired draft persistence/restoration, standardized validation, and `beforeunload` guards into `frontend/src/pages/Tasks/CreateTaskModal.jsx`, `frontend/src/pages/Workspaces/WorkspaceSettings.jsx`, and `frontend/src/pages/Settings/Settings.jsx`.
  - Added `frontend/src/lib/formUtils.test.js` (`node --test`).
- **2026-12-29 — `perf(frontend): add optimistic updates with rollback for notifications and task comments`.**
  - Extracted pure immutable notification cache reducers (`applyMarkRead`, `applyMarkAllRead`, `applyRemoveNotification`) into `frontend/src/lib/notificationOptimistic.js` (re-exported by `frontend/src/hooks/queries/useNotificationsQuery.js`).
  - Added TanStack Query optimistic updates (`cancelQueries`, snapshot + `setQueryData`, `onError` rollback + toast, `onSettled` invalidate) to `useNotificationMutations` (`markRead`, `markAllRead`, `remove`, `clearAll`).
  - Migrated `frontend/src/pages/Notifications/Notifications.jsx` from local `useState` to `useNotificationsQuery()` + `useNotificationMutations()` with `isPending` duplicate-click guards.
  - Updated `handleDeleteComment` in `frontend/src/pages/Tasks/TaskDetailsDrawer.jsx` to optimistically remove deleted comments and roll back on error.
  - Added `frontend/src/lib/optimisticHelpers.test.js` (`node --test`).
- **2026-12-29 — `perf(cache): configure Redis/LocMem CACHES, invalidation, and hit-rate metrics`.**
  Configured Django `CACHES` in `backend/config/settings/base.py` (uses
  `RedisCache` when `REDIS_URL` is active, `LocMemCache` fallback locally).
  Added `backend/common/cache.py` (`CacheMetricsRegistry`, `get_or_set_isolated`,
  `invalidate_key`), cached active JWT session checks in
  `backend/common/authentication.py` (30s TTL) and `ProjectsListService.get_projects_summary`
  in `backend/api/v1/projects/services.py` (invalidated on project creation and
  archival), wired `cache_metrics` into `backend/api/v1/ai/cache.py` and
  `GET /api/v1/ai/metrics/`, and documented the architecture in
  `backend/common/CACHING.md`.
- **2026-12-29 — `perf(db): add PostgreSQL connection pooling and composite indexes`.**
  Enabled persistent PostgreSQL connections (`CONN_MAX_AGE=60`,
  `CONN_HEALTH_CHECKS=True`) in `backend/config/settings/base.py`. Added
  justified composite indexes on `Task` (`task_assignee_status_due_idx`,
  `task_ws_status_due_idx`, `task_proj_status_idx`), `TaskComment`
  (`task_comment_task_created_idx`), and `Project` (`proj_ws_del_arch_status_idx`)
  with migrations `tasks/0003` and `projects/0004`. Added a 120-task volume
  regression test in `backend/apps/tasks/tests.py` confirming `global_tasks`
  stays at 4 queries.
- **2026-12-29 — `perf(backend): eliminate N+1 queries, consolidate aggregates, and clean auth I/O`.**
  Removed 7 synchronous `print()` debug calls per request in
  `backend/common/authentication.py` (`CookieJWTAuthentication`). Fixed
  `WorkspaceListSerializer.get_recent_members` in
  `backend/api/v1/workspaces/serializers.py` to slice prefetched `members` in
  Python (`list(obj.members.all())[:3]`) instead of bypassing prefetch cache.
  Consolidated `ProjectsListService.get_projects_summary` (`backend/api/v1/projects/services.py`)
  from 4 `.count()` queries to 1 conditional `aggregate()`, and consolidated
  `GlobalTaskService.get_global_tasks` (`backend/api/v1/tasks/services.py`)
  from 10 queries down to 4 queries. Added `test_global_tasks_uses_consolidated_queries`
  in `backend/apps/tasks/tests.py`.
- **2026-12-29 — `perf(frontend): lazy-load heavy modals, prefetch routes, and remove dead code`.**
  Lazy-loaded `TaskDetailsDrawer` and `CreateTaskModal` in
  `frontend/src/pages/Tasks/Tasks.jsx` and `InviteWorkspaceMemberModal` in
  `frontend/src/components/layout/WorkSpaceLayout.jsx`. Added route chunk
  prefetching on hover/focus in `frontend/src/routes/prefetch.js` and
  `frontend/src/components/common/Sidebar.jsx`. Removed unused imports/icons in
  `Navbar.jsx`, `Tasks.jsx`, and `Avatar.jsx` (added `loading="lazy"` +
  `decoding="async"` on avatar images).
- **2026-12-29 — `perf(frontend): adopt TanStack Query server state and route code splitting`.**
  Installed `@tanstack/react-query` (`frontend/package.json`), added
  `frontend/src/lib/queryClient.js` (`queryClient` + `queryKeys`), wrapped the
  app in `QueryClientProvider` (`frontend/src/main.jsx`), and created reusable
  query hooks under `frontend/src/hooks/queries/` (`useNotificationsQuery`,
  `useTasksQuery`, `useProjectsQuery`, `useActivityQuery`). Migrated
  `Navbar.jsx`, `Dashboard.jsx`, and `Tasks.jsx` to shared cached queries with
  automatic invalidation. Fixed `uiStore.closeSidebar` bug in
  `frontend/src/store/uiStore.js` (covered by `frontend/src/lib/uiStore.test.js`).
  Converted `frontend/src/routes/AppRoute.jsx` to `React.lazy()` + `Suspense`
  and added `manualChunks` in `frontend/vite.config.js`.
- **2026-12-29 — `feat(ai): wire frontend AIAssistant and AIProjectSummary to /api/v1/ai/*`.**
  Updated `frontend/src/api/aiAssistant.api.js` with clients for
  `/api/v1/ai/chat/`, `/api/v1/ai/conversations/`, `/api/v1/ai/knowledge/`,
  `/api/v1/ai/intelligence/summary/`, and `/api/v1/ai/metrics/` (keeping
  team chat summary helpers on `v1/communications/`). Wired
  `frontend/src/pages/AIAssistant/AiAssistant.jsx` to multi-turn AI chat with
  source citations, conversation creation/deletion, Workspace Health & Risks
  summary dialog, Knowledge Base (RAG) document indexing/deletion dialog, and
  skeleton loading. Wired `frontend/src/pages/Projects/Overview.jsx` and
  `frontend/src/pages/Projects/components/AIProjectSummary.jsx` to live
  project intelligence summaries.
- **2026-12-29 — `feat(ai): implement Phase 12 testing, evaluation, monitoring, and caching`.**
  Added structured latency/error/token/cost tracking in
  `backend/api/v1/ai/monitoring.py` (`AIMetricsRegistry`, `GET /api/v1/ai/metrics/`)
  wired into `AIService.generate_response()`, permission-scoped intelligence
  caching in `backend/api/v1/ai/cache.py` (`WorkspaceIntelligenceService`),
  3 Phase 12 evaluation/monitoring/caching tests in `backend/api/v1/ai/tests.py`,
  and the production-readiness review in `backend/api/v1/ai/PRODUCTION_READINESS.md`.
- **2026-12-29 — `feat(ai): implement Phase 11 advanced retrieval and workspace intelligence`.**
  Added `HybridRetriever` (`backend/api/v1/ai/intelligence/hybrid_retriever.py`)
  combining SQL `ContextEngine` and semantic `VectorRetriever` with relevance
  scoring, filtering, and grounded `sources` citations wired into
  `BasicAIAssistant`. Added `WorkspaceIntelligenceService`
  (`backend/api/v1/ai/intelligence/workspace_intelligence.py`) and
  `POST /api/v1/ai/intelligence/summary/` separating verified `facts` from
  `derived_insights` (risks, delays, workload imbalances, grounded
  recommendations, and optional AI narrative) plus `sources`. Added 3 evaluation
  tests in `backend/api/v1/ai/tests.py`.
- **2026-12-29 — `feat(ai): implement Phase 10 knowledge base and RAG foundation`.**
  Added `apps.knowledge` (`KnowledgeDocument`, `DocumentChunk`, migration
  `0001_initial`) linked to `apps.files.models.File` (no duplicated file
  storage) and registered it in `backend/config/settings/base.py`. Implemented
  text cleaning/chunking (`TextCleaner`, `TextChunker`), `DocumentIngestionService`,
  configurable `EmbeddingService` (`OpenAICompatibleEmbeddingProvider`), and
  permission-filtered `VectorRetriever` (supports `USE_PGVECTOR=True` `<=>`
  cosine search or in-process cosine fallback when local Postgres lacks
  `pgvector`) under `backend/api/v1/ai/rag/`, plus
  `/api/v1/ai/knowledge/documents/` and `/api/v1/ai/knowledge/search/`. Added
  3 RAG tests in `backend/api/v1/ai/tests.py`.
- **2026-12-29 — `feat(ai): implement Phase 9 conversation management and memory`.**
  Implemented `ConversationManager` in `backend/api/v1/ai/conversation/manager.py`
  reusing `apps.communications.models.Conversation`, `ConversationParticipant`,
  and `AIMessage` (no duplicated models) with PostgreSQL persistence, user +
  workspace ownership isolation, and bounded history trimming (`max_history_messages`
  / `max_history_tokens`). Wired session memory into `BasicAIAssistant`, added
  `GET`/`POST /api/v1/ai/conversations/` and
  `GET`/`DELETE /api/v1/ai/conversations/<conversation_id>/`, and added 3
  multi-turn, isolation, and trimming tests in `backend/api/v1/ai/tests.py`.
- **2026-12-29 — `feat(ai): implement Phase 8 basic AI assistant endpoint`.**
  Implemented `BasicAIAssistant` in `backend/api/v1/ai/assistant.py`
  orchestrating `IntentClassifier`, `ContextEngine` (`ContextRetriever` ->
  `PermissionFilter` -> `ContextBuilder`), `PromptManager`, and `AIService`,
  with honest handling for ambiguous, unsupported, and insufficient-context
  queries. Added `AIChatRequestSerializer`, `AIChatAPIView`, and
  `POST /api/v1/ai/chat/` in `backend/api/v1/ai/` and `backend/api/v1/urls.py`.
  Added 5 API integration tests in `backend/api/v1/ai/tests.py`.
- **2026-12-29 — `feat(ai): implement Phase 7 context construction and prompt orchestration`.**
  Implemented `ContextBuilder` in `backend/api/v1/ai/context/builder.py`
  (deduplication, field stripping, fact/insight separation, token-budget
  trimming, timestamps/metadata, and missing-section tracking), wired
  `ContextEngine` (`Retriever -> PermissionFilter -> ContextBuilder`) in
  `backend/api/v1/ai/context/engine.py`, and added versioned prompt templates
  and `PromptManager` under `backend/api/v1/ai/prompts/`. Added 5 unit and
  integration tests in `backend/api/v1/ai/tests.py`.
- **2026-12-29 — `feat(ai): implement Phase 6 permission-aware context filtering`.**
  Implemented `PermissionFilter` in `backend/api/v1/ai/context/permission_filter.py`
  enforcing active user status, `WorkspaceMember` membership,
  `WorkspaceSetting.ai_enabled`, non-deleted workspace projects/tasks/comments/activities,
  and `ConversationParticipant`-scoped non-deleted messages to prevent
  cross-workspace or unauthorized leakage. Wired `SecureContextRetrievalService`
  in `backend/api/v1/ai/context/engine.py` and added 4 security tests in
  `backend/api/v1/ai/tests.py`.
- **2026-12-29 — `feat(ai): implement Phase 5 intent classification`.**
  Added `backend/api/v1/ai/intent/schema.py` (`QueryIntent`,
  `ExtractedEntities`, `IntentClassificationResult`, `INTENT_SOURCE_MAP`, and
  `validate_classification_payload`) and `backend/api/v1/ai/intent/classifier.py`
  (`IntentClassifier`) powered by `AIService`, keeping classification decoupled
  from context retrieval and safely handling ambiguous, unsupported, and
  malformed outputs. Added 5 unit tests in `backend/api/v1/ai/tests.py`.
- **2026-12-29 — `feat(ai): implement Phase 4 context retrieval engine`.**
  Added modular retrievers under `backend/api/v1/ai/context/retrievers/`
  (`user_retriever.py`, `workspace_retriever.py`, `project_retriever.py`,
  `task_retriever.py`, `activity_retriever.py`, `conversation_retriever.py`)
  and implemented `ContextRetriever` in `backend/api/v1/ai/context/retriever.py`
  with selective keyword/entity routing, Phase 3 data-access delegation, and
  fault-tolerant per-source error handling. Added 4 retrieval unit tests in
  `backend/api/v1/ai/tests.py`.
- **2026-12-29 — `feat(ai): implement Phase 3 context data source integration`.**
  Added modular, permission-checked, query-optimized data-access services under
  `backend/api/v1/ai/context/sources/` for all 8 Collabrix data sources:
  `users.py` (`UserDataSource`), `workspaces.py` (`WorkspaceDataSource`),
  `members.py` (`WorkspaceMemberDataSource`), `projects.py` (`ProjectDataSource`),
  `tasks.py` (`TaskDataSource`), `comments.py` (`TaskCommentDataSource`),
  `activities.py` (`ActivityDataSource`), and `chat.py` (`ChatMessageDataSource`).
  All services reuse existing `apps.*` models with `select_related`/`only`,
  exclude deleted projects/messages, and return `None`/`[]` for unauthorized or
  missing records. Also updated default `GROQ_MODEL` to `openai/gpt-oss-20b`
  and verified live Groq prompt-to-response generation (`GROQ_OK`) plus all 10
  `api.v1.ai` tests.
- **2026-12-29 — `feat(ai): implement Phase 2 AI provider integration (Groq)`.**
  Added `backend/api/v1/ai/exceptions.py` (`AIError`, `AIConfigurationError`,
  `AITimeoutError`, `AIProviderError`), `backend/api/v1/ai/integrations/groq_provider.py`
  (`GroqProvider` with timeout, exponential-backoff retries on 429/5xx/network
  errors, and safe error parsing), `backend/api/v1/ai/providers/factory.py`
  (`get_ai_provider`), and centralized `AIService` in
  `backend/api/v1/ai/services/ai_service.py`. Added `AI_PROVIDER`, `GROQ_API_KEY`,
  `GROQ_MODEL`, `GROQ_BASE_URL`, and `AI_MAX_RETRIES` to
  `backend/config/settings/base.py` and `backend/.env.example`. Verified with 8
  passing `api.v1.ai` tests (mocked HTTP; no live Groq call made yet because
  `GROQ_API_KEY` in `backend/.env` is still a placeholder).
- **2026-12-29 — `feat(ai): implement Phase 1 AI architecture and foundation`.**
  Scaffolded the modular, provider-independent AI foundation under
  `backend/api/v1/ai/` (`assistant.py`, `context/{engine,retriever,permission_filter,builder}.py`,
  `conversation/manager.py`, `providers/base.py`, `services/ai_service.py`) and
  documented the full Phase 1 architecture, existing Collabrix data sources,
  permission boundaries, and request-to-response flow in
  `backend/api/v1/ai/ARCHITECTURE.md`. No concrete provider integration, RAG,
  duplicated models, or AI feature endpoints were added in this phase.
  Verified with `python -m compileall api/v1/ai`.
- **2026-12-29 — `feat(tasks): add comments inside task details sidebar`.**
  Added `GET`/`POST /api/v1/tasks/<task_id>/comments/` and
  `PATCH`/`DELETE /api/v1/tasks/comments/<comment_id>/` via
  `TaskCommentSerializer`, `TaskCommentInputSerializer`, `TaskCommentService`,
  `TaskCommentsAPIView`, and `TaskCommentDetailAPIView` in `backend/api/v1/tasks/`.
  Added `getTaskComments`, `createTaskComment`, `updateTaskComment`, and
  `deleteTaskComment` in `frontend/src/api/task.api.js` and made the
  `Overview | Comments | Files` tabs in
  `frontend/src/pages/Tasks/TaskDetailsDrawer.jsx` interactive with live
  comment listing, posting, author-only inline editing/deletion, and skeleton
  loading. Verified with 4 passing `apps.tasks` API tests and `npm run build`.
- **2026-12-29 — `fix(tasks): close task drawer overflow menu on outside click or Escape`.**
  Replaced the native `<details>` overflow menu in `DrawerHeader`
  (`frontend/src/pages/Tasks/TaskDetailsDrawer.jsx`) with a React-controlled
  dropdown (`menuOpen` + `menuRef`) that closes when clicking anywhere outside
  the menu, pressing `Escape`, or selecting a menu item. Verified with
  `npm run build`.
- **2026-12-29 — `fix(workspaces): display workspace header member, project, and task counts`.**
  Fixed field-name mismatch in `frontend/src/components/layout/WorkSpaceLayout.jsx`
  where `WorkspaceHeader` read `workspace.members`, `workspace.projects`, and
  `workspace.totalTasks` instead of the API's `members_count`, `projects_count`,
  and `tasks_count`, and added a skeleton header state while loading.
- **2026-12-29 — `feat(ui): add dynamic dashboard, login password toggle, and skeleton loading`.**
  Replaced static fixture data in `frontend/src/pages/Dashboard/Dashboard.jsx`
  with live API calls (`globalProjects`, `getGlobalTasks`, `myActivityWS`,
  `getNotifications`), user greeting from `useAuthStore`, and interactive
  navigation. Added a show/hide password toggle (`EyeIcon` / `EyeOffIcon`) to
  `frontend/src/pages/Auth/Login.jsx`. Added reusable `Skeleton`, `SkeletonText`,
  and `SkeletonCardList` components in `frontend/src/components/ui/Skeleton.jsx`
  and wired skeleton loading states into `Dashboard.jsx`, `Tasks.jsx`,
  `TaskDetailsDrawer.jsx`, `Notifications.jsx`, `Settings.jsx`, and `Chats.jsx`.
  Verified with ESLint (on `Skeleton.jsx`, `Dashboard.jsx`, `Login.jsx`,
  `Notifications.jsx`, `Chats.jsx`) and `npm run build`.
- **2026-12-29 — `feat(tasks): allow updating tasks including completed tasks`.**
  Added `PATCH`/`PUT /api/v1/tasks/<task_id>/` via `UpdateTaskSerializer`,
  `TaskActionService.update_task`, and `DeleteTaskAPIView.patch`/`put` in
  `backend/api/v1/tasks/` so workspace/project members can update `title`,
  `description`, `priority`, `status`, `due_date`, `assignee_id`, and
  `milestone_id` even when a task is already `COMPLETED` (reopening clears
  `completed_at`; completing sets `completed_at`). Added `updateTask`,
  `completeTask`, and `deleteTask` helpers in `frontend/src/api/task.api.js`
  and an inline Edit mode in `frontend/src/pages/Tasks/TaskDetailsDrawer.jsx`
  wired to refresh `frontend/src/pages/Tasks/Tasks.jsx`. Verified with 3
  passing `apps.tasks` API tests and `npm run build`.
- **2026-12-29 — `feat(chat): highlight current user's sender name in green`.**
  Updated `MessageBubble` in `frontend/src/pages/chats/Chats.jsx` so messages
  owned by the authenticated user render their sender name in green
  (`text-emerald-600 dark:text-emerald-400`) across both active and deleted
  message states. Verified with ESLint and `npm run build`.
- **2026-12-29 — `feat(workspaces): accept invitations from notifications and clarify email delivery`.**
  Added an authenticated notification-ID acceptance endpoint that verifies the
  notification recipient, invitation email, and workspace before reusing the
  existing acceptance service. Added Accept invitation actions to the
  notifications page and navbar dropdown, and made acceptance notifications
  non-actionable. Invitation emails now identify the inviter and include
  workspace description, role, expiry, and acceptance URL. Gmail SMTP is
  environment-configured; absent credentials and SMTP delivery failures now
  return an explicit service error instead of silently appearing successful.
  Frontend production build and Python syntax compilation passed. The focused
  backend tests could not run because Django is not installed in this
  worktree; SMTP delivery was not tested with live credentials.
- **2026-12-29 — `fix(auth): complete email password reset delivery`.**
  Connected the existing forgot-password/reset pages and endpoints to the
  configured SMTP sender. Reset emails now greet the account holder and link
  to the existing one-hour reset form. Successful new requests invalidate
  older links; delivery failures are logged and their unsent token is
  invalidated while the generic response preserves account-enumeration
  protection. Successful reset consumes all outstanding reset tokens and
  revokes existing sessions. Added API coverage for delivery, reset, expiry,
  single-use links, unknown emails, and SMTP failure. Django tests remain
  unrun because Django is unavailable in this worktree.
- **2026-12-29 — `fix(chat): allow configured frontend WebSocket origins`.**
  Replaced host-only WebSocket origin validation with the explicit
  `CORS_ALLOWED_ORIGINS` allowlist, aligning WebSocket handshakes with the
  frontend origins already allowed for credentialed REST requests. Verified
  with an authenticated localhost-origin WebSocket handshake regression test.
- **2026-12-29 — `fix(workspaces): restore invitation acceptance flow`.**
  Fixed invitation email URLs to match `/invitations/<token>/accept`, carried
  the invitation destination through login/registration, and made valid
  duplicate acceptance requests idempotent while retaining invited-email
  authorization. Covered URL delivery, case-insensitive email matching,
  repeat acceptance, and the authenticated API path.
- **2026-12-29 — `fix(chat): finish communication membership lifecycle gaps`.**
  Added the project-member removal API at
  `DELETE /api/v1/projects/<project_id>/members/<member_id>/`, with admin-only
  authorization and project-chat participant cleanup. Hardened project-chat
  access/listing so a conversation whose project belongs to another workspace
  is rejected. Added regression coverage and completed the communication suite
  at 39 tests.
- **2026-12-29 — `feat(chat): implement Phase 7.8 AI conversations and summaries`.**
  Added private, workspace-member-scoped AI conversations with persisted user /
  assistant turns, a configurable OpenAI-compatible provider, and summaries
  over authorized non-deleted team chat history. Context is limited to the
  member's workspace, projects, and tasks; summaries are requester-private.
  Added AI status/session/history/send and summary APIs plus an API-backed
  assistant UI. Verified with all 37 communications tests, frontend ESLint and
  production build, Python compilation, and migration application. Provider
  behavior was tested with mocks; no live provider call was made.
- **2026-12-29 — `feat(chat): implement Phase 7.7 direct messages`.**
  Added one-to-one direct conversations, unique per user pair within a
  workspace, with `POST /api/v1/communications/conversations/direct/` validating
  both users' current workspace membership and returning the other participant.
  Added participant-safe REST/WebSocket delivery and a new-message picker plus
  Direct filter in the shared chat UI. Membership cleanup removes DM access;
  opening the pair again reuses its conversation. Verified with the 32-test
  communications suite, frontend ESLint/build, and Python compilation.
- **2026-12-29 — `feat(chat): implement Phase 7.6 typing and presence`.**
  Replaced process-local online counts with database-backed connection leases,
  refreshed by WebSocket heartbeats and removed on disconnect. Presence
  snapshots and peer broadcasts respect current workspace/project membership.
  The chat store expires stale presence after 75 seconds and typing indicators
  after 5 seconds; switching conversations cleans up the old typing state.
  Verified with all 26 communications tests, frontend ESLint/build, and Python
  syntax compilation.
- **2026-12-28 — `feat(chat): implement Phase 7.5 conversation and message search`.**
  Added `GET /api/v1/communications/conversations/<conversation_id>/messages/search/?q=`
  backed by `CommunicationService.search_messages` (participant-only,
  case-insensitive substring match, excludes deleted messages, returns up to
  50 newest matches with batch-attached files). Added `searchConversationMessages`
  in `communication.api.js`, live sidebar conversation filtering, and a
  toggleable in-conversation message search bar/results panel in `Chats.jsx`.
  Verified with `test_search_messages_participant_only_and_excludes_deleted`.
- **2026-12-28 — `feat(chat): implement Phase 7.4 file attachments via File/FileAttach`.**
  Updated `POST /api/v1/communications/conversations/<conversation_id>/messages/`
  to accept `multipart/form-data` (`attachments`, up to 5 files, 10 MB each)
  alongside JSON, persisting `apps.files.models.File` and
  `FileAttach(resource_type="MESSAGE")` inside `CommunicationService.create_message`
  (allowing file-only messages with blank content). Added batch
  `attach_files_to_messages` to prevent N+1 queries on message history, extended
  `MessageSerializer` with `attachments` (hidden when deleted), updated
  `communication.api.js` and `chatStore.js` for `FormData` uploads, and added
  file picker, pending chips, image thumbnails, and document download cards in
  `Chats.jsx`. Verified with
  `test_send_message_with_file_attachment_and_deleted_hides_attachments`.
- **2026-12-28 — `feat(chat): implement Phase 7.3 pinned messages (REST, WS, UI)`.**
  Added `POST /api/v1/communications/messages/<message_id>/pin/`,
  `GET /api/v1/communications/conversations/<conversation_id>/pins/`, and
  WebSocket `message.pin` action backed by `CommunicationService.toggle_pin_message`
  and `get_pinned_messages`. Restricted pinning to conversation moderators via
  `_can_moderate` and exposed `can_moderate` on `ConversationListSerializer`.
  Extended `MessageSerializer` with `is_pinned`, `pinned_at`, and
  `pinned_by_id`, cleared pin metadata on soft delete, added `togglePin` to
  `chatStore.js`, and added an expandable pinned banner + hover Pin/Unpin
  action in `Chats.jsx`. Verified with
  `test_pin_unpin_permissions_and_delete_clears_pin`.
- **2026-12-28 — `feat(chat): implement Phase 7.2 mentions and notifications`.**
  Added `NotificationService.message_mentioned` (`MENTION` / `MESSAGE`) in
  `backend/api/v1/notifications/services.py` and wired `_sync_mentions` into
  `CommunicationService.create_message` and `update_message`. Parses
  `@username` against active conversation members (ignoring self and
  outsiders), persists `MessageMention`, and notifies only newly added
  mentions so edits never duplicate alerts. Extended `MessageSerializer` with
  `mentions`, prefetched `message_mentions__mention_user`, added mention
  highlight rendering in `Chats.jsx`, and verified with
  `test_mentions_create_notifications_once_and_ignore_self_or_outsider`.
- **2026-12-28 — `feat(chat): implement Phase 7.1 message reactions (REST, WS, UI)`.**
  Added `POST /api/v1/communications/messages/<message_id>/reactions/` and
  WebSocket `reaction.toggle` action backed by
  `CommunicationService.toggle_reaction` (participant-only, rejects deleted
  messages, broadcasts `message.updated` via `transaction.on_commit`). Extended
  `MessageSerializer` with grouped `reactions` (`emoji`, `count`, `user_ids`)
  and prefetched `message_reactions` in `get_messages`. Added
  `toggleMessageReaction` in `communication.api.js`, `toggleReaction` in
  `chatStore.js`, and reaction picker popover + interactive reaction pills in
  `Chats.jsx`. Added `test_toggle_reaction_add_remove_and_deleted_rejected`
  (passing).
- **2026-12-28 — `fix(chat): serialize WebSocket message payloads via DRF JSONRenderer`.**
  Fixed a `TypeError: Object of type UUID is not JSON serializable` in
  `backend/api/v1/communications/realtime.py` caught by WebSocket tests so
  Channels `send_json` payloads match REST JSON output identically.
- **2026-12-28 — `test(chat): expand backend suite for REST pagination and WebSockets`.**
  Updated `backend/apps/communications/tests.py` (fixed missing `ProjectMember`
  import) and added tests for 15-minute edit cutoff, stale project membership
  denial, non-admin delete denial, unread count updates/reset, 55-message cursor
  pagination order and non-overlap, REST send/edit/delete/404 checks,
  unauthenticated WebSocket rejection (`4401`), ping/pong heartbeat, live
  `message.created` broadcast delivery, and outsider blocking. Verified all
  18 tests pass against PostgreSQL (`manage.py test apps.communications`).
- **2026-12-28 — `fix(chat): resolve ESLint hook/import warnings in Chats.jsx`.**
  Removed unused `React` default import and replaced synchronous `setState` in
  `useEffect` with a keyed `ChatsContent` component for route-scope resets and
  explicit event-handler resets on conversation switch/back. ESLint passes with
  0 errors on all chat frontend files and `npm run build` succeeds.
- **2026-12-28 — `feat(chat): configure Channels, Redis, and cookie-JWT ASGI auth`.**
  Added `daphne`, `channels`, and `channels-redis` to `backend/venv` and
  configured `ASGI_APPLICATION` and `CHANNEL_LAYERS` in
  `backend/config/settings/base.py` (uses `RedisChannelLayer` when `REDIS_URL`
  is set, with `InMemoryChannelLayer` fallback when unset or
  `USE_IN_MEMORY_CHANNEL_LAYER=True`). Added
  `backend/common/ws_auth.py` (`CookieJWTAuthMiddleware`) reusing the
  `access_token` cookie (or Bearer header) and `SessionsModel` revocation check.
  Updated `backend/config/asgi.py` with `ProtocolTypeRouter`,
  `AllowedHostsOriginValidator`, `CookieJWTAuthMiddleware`, and WebSocket
  routing at `ws/communications/`.
- **2026-12-28 — `feat(chat): add real-time WebSocket consumer and broadcast hooks`.**
  Added `backend/api/v1/communications/realtime.py`,
  `backend/api/v1/communications/consumers.py` (`ChatConsumer`), and
  `backend/api/v1/communications/routing.py`. Wired `transaction.on_commit`
  broadcasts (`message.created`, `message.updated`, `message.deleted`) into
  `CommunicationService` for all authorized participants' user groups so REST
  and WebSocket mutations share identical validation, membership checks, and
  event delivery.
- **2026-12-28 — `feat(chat): add reconnecting frontend WebSocket sync`.**
  Added `frontend/src/api/chatSocket.js` with exponential backoff reconnect,
  heartbeat pings, and auth-close handling (`4401`). Extended
  `frontend/src/store/chatStore.js` with `socketStatus`, `handleRealtimeEvent`
  (deduped append, sidebar preview, unread increment, activity re-sort), and
  `refetchActiveState`. Wired live socket sync, reconnect REST refetch fallback,
  auto mark-read for incoming open-conversation messages, and offline/reconnecting
  header pill into `frontend/src/pages/chats/Chats.jsx`.
- **2026-12-27 — `fix(chat): harden chatStore state sync and pagination guards`.**
  Updated `frontend/src/store/chatStore.js` to sync `conversation.latest_message`
  on message edit/delete, add per-conversation `isLoadingOlderByConversation`
  loading flags and duplicate-call guards, deduplicate merged messages by ID,
  prevent stale `fetchMessages` responses from clobbering newer selections,
  and capture errors across all mutations.
- **2026-12-27 — `feat(chat): replace static Chats UI with REST-backed shared component`.**
  Replaced all fixture data in `frontend/src/pages/chats/Chats.jsx` with live
  state via `useChatStore` and `useAuthStore`. Wired clickable conversation
  rows, stateful `All`/`Workspace`/`Project` filters, route-based scoping for
  `/chats`, `/workspaces/:workspaceId/chat`, and `/projects/:projectId/chats`,
  cursor-based "Load older messages", auto mark-read on open, message send,
  owner-only inline edit (within 15 minutes), owner-only soft delete via
  `ConfirmDialog`, mobile back navigation, and loading/error/empty states.
  Removed deferred non-MVP UI controls (pins, reactions, mentions, emoji picker,
  and inert search/menu).
- **2026-12-26 — `docs(chat): lock the chat MVP scope`.** Agreed on workspace
  general chat and project chat as the first release; direct/AI chats,
  attachments, reactions, mentions, pins, search, presence, typing indicators,
  and threads are deferred. MVP messages are plain text, sender-editable for
  15 minutes, soft-deletable, and use role-based moderation.
- **2026-12-26 — `feat(chat): guard conversation scope and history queries`.**
  Added the Phase 1 model constraints and indexes in
  `backend/apps/communications/models.py`, migration
  `backend/apps/communications/migrations/0003_conversation_mvp_constraints_and_indexes.py`,
  and model constraint tests in `backend/apps/communications/tests.py`.
- **2026-12-26 — `feat(chat): add secure conversation and message REST APIs`.**
  Added `backend/api/v1/communications/` and registered it under
  `/api/v1/communications/`. The API supports participant-scoped conversation
  listing, cursor-paginated message history, plain-text message creation,
  15-minute sender-only editing, sender/admin soft deletion, and read markers.
- **2026-12-26 — `test(chat): cover message access and lifecycle rules`.**
  Added communication service tests for participant-only access, send, edit,
  moderation deletion, and read-marker behavior.
- **2026-12-26 — `feat(chat): synchronize chat participants with memberships`.**
  Added `ConversationLifecycleService`, wired it into workspace creation,
  invitation acceptance, member leave/removal, project creation, and project
  member addition. Added a data migration that backfills conversations and
  participants for existing workspaces/projects, plus lifecycle tests.

## 1. What this project is

Collabrix is an AI-native collaboration workspace for developer teams, student
groups, startups, and other small teams. The intended product combines a
workspace/team hierarchy, project and task management, communication, files,
notifications, activity/audit trails, collaborative documents, analytics, and
an AI assistant.

The current application is a React/Vite frontend backed by a Django REST
Framework monolith. The strongest implemented verticals are authentication,
workspace membership/invitations, projects, tasks, milestones, files,
notifications, user settings, and activity feeds. Chat has its MVP backend,
lifecycle sync, REST APIs, Channels WebSocket delivery, real-time React UI,
and Phase 7.1–7.8 enhancements wired up.

## 2. Read these first

| Purpose | File | Notes |
| --- | --- | --- |
| Product intent and MVP | `AI_Collaboration_Workspace_PRD.pdf` | MVP: auth, workspace/team management, real-time chat, Kanban, collaborative notes, AI summaries, productivity dashboards. |
| Delivery sequence | `AI_Collaboration_Workspace_Roadmap.pdf` | Ten phases: foundation, auth, workspaces, real-time, tasks, docs, AI, analytics, GitHub, deployment. |
| Intended data domain | `Collabrix ERD.pdf` | Covers users, workspaces, projects, tasks, communication, files, notifications, audit logs. Compare with model code for the current schema. |
| Older overview/setup reference | `README.md` | Good high-level description, but endpoint lists and feature-completion statements are not authoritative. |
| Current frontend dependencies/scripts | `frontend/package.json` | `npm run dev`, `npm run build`, `npm run lint`. |
| Django configuration | `backend/config/settings/base.py` | PostgreSQL config, JWT/cookie authentication, CORS, media files, installed apps. |
| Actual API route registry | `backend/api/v1/urls.py` | Start here, then follow the feature-specific `urls.py`. |
| Actual browser route registry | `frontend/src/routes/AppRoute.jsx` | Start here for page/layout navigation. |

## 3. Architecture at a glance

```text
React 19 + Vite + Tailwind + Zustand
  frontend/src/api/*.api.js  -->  http://localhost:8000/api/v1/*
                                   Django REST Framework
                                   backend/api/v1/<feature>/{views,services,serializers,urls}.py
                                               |
                                   backend/apps/<domain>/models.py
                                               |
                                   PostgreSQL (configured) / local SQLite files present
```

- The frontend `.env` sets `VITE_API_URL=http://localhost:8000/api`; API helper
  paths add `v1/...`, producing `/api/v1/...`.
- The backend uses a custom `UserModel`, UUID base models, JWT authentication
  (including cookie support), DRF serializers, and a feature-level service
  layer. Keep business logic in `api/v1/<feature>/services.py`, not page views
  or Django models, to match the existing approach.
- Chat uses Channels/ASGI; Redis is used when `REDIS_URL` is configured, while
  the local fallback is in-memory. Presence state is stored as expiring
  database connection leases. AI chat calls a configurable OpenAI-compatible
  provider; set `OPENAI_API_KEY` to enable it.
- `backend/config/settings/base.py` is configured for PostgreSQL. `backend/db.sqlite3`
  and `backend/config/db.sqlite3` exist, but they do not make the current
  configured database SQLite.

## 4. Repository map

```text
backend/
  apps/                         # Domain models and migrations
    accounts/                   # User, settings, sessions, reset/verification tokens
    workspaces/                 # Workspace, settings, membership, invitations
    projects/                   # Project, membership, milestones
    tasks/                      # Task, task comments
    files/                      # Uploaded files and generic attachments
    notifications/              # In-app notifications
    audit/                      # EventLog records
    communications/             # Conversation/message models and migrations
  api/v1/                       # Feature APIs: views -> services -> serializers
  common/                       # UUID/timestamp models, cookie JWT, permissions, middleware, errors
  config/                       # Django settings, URL configuration, WSGI/ASGI
  uploads/                      # Development media files; do not treat as source fixtures

frontend/
  src/routes/AppRoute.jsx       # Browser route tree
  src/pages/                    # Route-level UI by feature
  src/components/               # Shared UI/layout components
  src/api/                      # Axios feature clients
  src/store/                    # Zustand stores: auth, workspace, settings, UI
  src/config/env.js             # Vite environment mapping
  src/utils/                    # Media URLs, date/validation/error helpers, etc.

AI_HANDOFF.md                   # This document
```

## 5. Current data model

All primary entities use UUID-oriented base models. Use model code as the
schema authority.

| Domain | Main models | Important relationships |
| --- | --- | --- |
| Accounts | `UserModel`, `UserSettingsModel`, `SessionsModel`, password-reset and email-verification tokens | User has one settings record and many sessions/tokens; user avatar links to `files.File`. |
| Workspaces | `Workspace`, `WorkspaceSetting`, `WorkspaceMember`, `Invitation` | Workspace has an owner, one setting record, many members/projects/tasks/files/conversations/event logs. Membership is unique by user+workspace. |
| Projects | `Project`, `ProjectMember`, `Milestone` | Project belongs to a workspace and owner; project membership is unique by user+project; milestone belongs to project. |
| Tasks | `Task`, `TaskComment` | A task belongs to workspace; may link to project, milestone, assignee, and parent task. Comments are linked to task and author. |
| Files | `File`, `FileAttach` | File may belong to workspace and has uploader/media metadata; generic attachment records can target message, task, or task comment. |
| Notifications/audit | `Notification`, `EventLog` | Notifications have actor/recipient/workspace/optional target; events carry workspace, optional project, actor, resource and JSON metadata. |
| Communications | `Conversation`, `Message`, `AIMessage`, `ConversationSummary`, `ChatConnection`, plus reactions/mentions/read-related models | Workspace/project lifecycle synchronization, participant-scoped REST APIs, Channels WebSocket delivery (`ws/communications/`), and real-time chat/AI assistant UIs are wired up. |

## 6. What is implemented now

### Backend/API source present

| Area | Main source paths | Current capability |
| --- | --- | --- |
| Authentication | `backend/api/v1/accounts/` | Register, login, logout, forgot-password, reset-password. No `auth/refresh/` or `verify-email/` URL is registered despite older README references. |
| Profiles/settings | `backend/api/v1/profiles/`, `backend/api/v1/settings/` | Current profile; profile/avatar, appearance, notification and password settings; delete account; session revocation. |
| Workspaces | `backend/api/v1/workspaces/` | List/create/detail/overview/projects/members, invitations, role changes, leave, deletion, general/preferences settings, activity, file listing. |
| Projects | `backend/api/v1/projects/` | List/create/detail/overview/tasks/members/available members, logo upload, archive state, activity, milestone CRUD. |
| Tasks | `backend/api/v1/tasks/` | Global task list, create by workspace, task details, complete and delete. The task model supports hierarchy/comments, but comments/subtasks do not have dedicated API routes registered here. |
| Notifications | `backend/api/v1/notifications/` | List, mark one/all read, clear all, delete one. |
| Files/activity | `backend/api/v1/files/`, `backend/api/v1/activity/` | Workspace file operations/detail route and current-user/workspace/project activity feeds. |
| Communication domain | `backend/apps/communications/`, `backend/api/v1/communications/` | Workspace/project and AI conversation lifecycle, message history/send, chat summaries, read markers, Channels WebSocket consumer (`ws/communications/`), and real-time chat/AI assistant UIs are implemented. |

### Frontend pages and integration state

- **Connected to APIs:** auth, workspaces, workspace members/settings/files/overview,
  projects/overview/members/tasks/milestones, global tasks, profile/settings,
  notifications, chat REST and WebSocket features via `communication.api.js`,
  `chatSocket.js`, and `chatStore.js`, and AI assistant sessions/summaries via
  `aiAssistant.api.js`. Look in `frontend/src/api/` for the exact client call
  paired with each page.
- **Layout/navigation:** global dashboard shell is under
  `frontend/src/components/layout/DashboardLayout.jsx`; workspace and project
  nested shells are `WorkSpaceLayout.jsx` and `ProjectLayout.jsx`.
- **State:** `authStore.js`, `wsStore.js`, `settingsStore.js`, and `uiStore.js`
  are the active Zustand stores. Feature pages frequently fetch directly through
  their API helper instead of adding feature stores.

## 7. Browser routes and actual API routes

### Important browser routes

- Public: `/`, `/login`, `/register`, `/forgot-password`, `/reset-password/:token`,
  `/invitations/:token/accept`.
- Authenticated global: `/dashboard`, `/workspaces`, `/projects`, `/tasks`,
  `/chats`, `/ai-assistant`, `/profile`, `/settings`, `/notifications`.
- Workspace scope: `/workspaces/:workspaceId` plus `projects`, `members`,
  `chat`, `settings`, and `files`.
- Project scope: `/projects/:projectId` plus `tasks`, `members`, and `chats`.

### Important API route prefixes

All are under `/api/v1/`: `auth/`, `workspaces/`, `projects/`, `tasks/`,
`notifications/`, `profiles/`, `settings/`, `activity/`, `files/`, and
`communications/`. Check
each feature's `urls.py` before adding or calling an endpoint; REST naming is
currently action-oriented (for example `workspaces/list/`, `projects/create/`)
rather than a uniform resource convention.

## 8. Product-roadmap status

| Roadmap phase | Status from current source |
| --- | --- |
| Foundation, schema, auth | Substantially implemented. Dependency installation/reproducibility still needs work. |
| Workspaces and teams | Substantially implemented, including memberships, invitations, roles and settings. |
| Projects/tasks/Kanban | CRUD-style task/project flows, milestones, task status and activity are present. No verified drag-and-drop Kanban or live updates. |
| Real-time communication | Chat MVP Phases 0–6 and Phase 7.1–7.8 (reactions, mentions/notifications, pins, attachments, search, typing/presence, direct messages, and AI conversations/summaries) are implemented. |
| Collaborative docs | Not implemented; there is file storage, which is not collaborative document editing/versioning. |
| AI workflows | Workspace-scoped AI conversations and private chat summaries are implemented through a configurable OpenAI-compatible provider. Live provider integration requires `OPENAI_API_KEY`; requests were verified with mocked provider responses. |
| Analytics/productivity | Overview/activity UI and APIs exist; no dedicated analytics/dashboard domain is evident. |
| GitHub integration | Not implemented. |
| Deployment/QA | No Docker/CI/deployment configuration or pinned backend dependency manifest found. |

## 9. Working-tree context

This handoff describes a source snapshot, not the current workspace state.
Check `git status --short` and relevant diffs before editing; preserve
unrelated uncommitted work.

## 10. Known drift, gaps, and hazards

1. **Do not trust the root README's endpoint list or "supported features"
   checklist without checking route/source code.** Some advertised endpoints
   are still not registered/connected in the current app.
2. **Backend setup is not reproducible from the repository alone.** There is
   no `requirements.txt`, `pyproject.toml`, `Pipfile`, container setup, or
   lockfile. A clean Python 3.11 environment could not run `manage.py check`
   because Django was missing. Add a pinned dependency manifest before treating
   this as deployment-ready.
3. **Backend configuration requires environment values.** `SECRET_KEY`,
   database variables, and `ALLOWED_HOSTS` are read by `python-decouple`.
   Never commit real values from `backend/.env`.
4. **Database ambiguity:** settings target PostgreSQL, while SQLite database
   files are committed/present. Decide and document the supported local path.
5. **API contract inconsistency is possible.** The frontend API base ends at
   `/api` and helpers prepend `v1/`; maintain that pairing. Also check HTTP
   verbs in the feature helper rather than assuming conventional REST behavior.
6. **Chat tests and runtime:** the communications tests cover models, services,
   lifecycle, REST pagination, and WebSocket behavior. Multi-worker WebSocket
   delivery requires Redis configured via `REDIS_URL`; local fallback is
   in-memory.
7. **Coverage outside communications remains uneven.** Add focused service/API
   tests as other features change; chat coverage does not imply project-wide
   coverage.

## 11. Validation snapshot

- All 39 communications backend tests passed using a temporary Django 5.2
  environment and SQLite test database; the repository still has no pinned
  backend dependency manifest.
- Chat and AI assistant frontend ESLint and `npm run build` passed.
- Vite warned that browser data is stale and emitted one minified JS chunk over
  500 kB; neither blocked the build.
- Python syntax compilation and migration application passed.
- Django 5.2 `makemigrations --check` still reports two existing auto-index name
  differences on `Conversation` and `Message`; no follow-up migration was
  created for that unrelated drift.

## 12. Suggested next implementation order

1. Stabilize backend setup: add a pinned dependency manifest, document the
   supported local database, and run migrations/checks/tests in a clean
   environment.
2. Finish the task vertical, collaborative documents, analytics, and GitHub
   integration as separate scoped work after the chat sequence.

## 13. Working conventions for the next AI/developer

- Preserve UUIDs, service-layer logic, serializers, and permission checks.
- Follow the feature layout already used: `apps/<domain>/models.py` plus
  `api/v1/<domain>/{serializers,services,views,urls}.py`, then a frontend API
  helper and page/component integration.
- Add migrations for model changes and do not manually edit prior migrations
  that may already be applied.
- When integrating a page, replace fixture data deliberately and preserve
  existing loading/error/empty UI states where present.
- Verify frontend with `npm run build`; after backend bootstrap exists, run
  `python manage.py check` and focused tests. Do not claim real-time or AI
  functionality from a visual-only page.
- Keep this file current whenever a roadmap phase, API contract, or directory
  ownership materially changes.
