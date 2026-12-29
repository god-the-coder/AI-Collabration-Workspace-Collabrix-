# Collabrix: AI Engineering Handoff

> **Snapshot:** 2026-12-28. Treat this file and the source tree as the working
> truth. The product PDFs define the intended product; the root README is
> useful background but is partly aspirational and has drifted from the routes
> and files currently present.

## Change log (AI implementation work)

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
notifications, user settings, and activity feeds. Chat now has its MVP
backend, lifecycle sync, REST APIs, Channels/Redis WebSocket delivery, and
real-time React UI wired up (AI still has a static/fixture frontend shell).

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
- No Django Channels, Redis configuration, ASGI real-time wiring, or OpenAI
  integration is present in the active settings/routes. The PRD/roadmap call
  these future work, not completed infrastructure.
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
| Communications | `Conversation`, `Message`, plus reactions/mentions/read-related models | Workspace/project lifecycle synchronization, participant-scoped REST APIs, Channels/Redis WebSocket delivery (`ws/communications/`), and real-time `Chats.jsx` are wired up. |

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
| Files/activity | `backend/api/v1/files/`, `backend/api/v1/activity/` | Workspace file operations/detail route and current-user/workspace/project activity feeds. These are newly added, uncommitted work at this snapshot. |
| Communication domain | `backend/apps/communications/`, `backend/api/v1/communications/` | Workspace/project conversation lifecycle, message history, send/edit/soft-delete, read-marker APIs, Channels WebSocket consumer (`ws/communications/`), and real-time `Chats.jsx` are implemented. |

### Frontend pages and integration state

- **Connected to APIs:** auth, workspaces, workspace members/settings/files/overview,
  projects/overview/members/tasks/milestones, global tasks, profile/settings,
  notifications, chat MVP (REST only via `communication.api.js` and `chatStore.js`),
  activity components and file helpers. Look in `frontend/src/api/`
  for the exact client call paired with each page.
- **Static/demo UI needing integration:** `frontend/src/pages/AIAssistant/AiAssistant.jsx`
  uses hard-coded prompts and responses. It is a presentation scaffold, not real AI.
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
| Real-time communication | Chat MVP Phases 0–6 complete + Phase 7.1 (Reactions), 7.2 (Mentions & notifications), 7.3 (Pinned messages), 7.4 (File attachments), and 7.5 (Search) implemented and tested. Remaining Phase 7 enhancements: typing/presence, DMs, and AI chat. |
| Collaborative docs | Not implemented; there is file storage, which is not collaborative document editing/versioning. |
| AI workflows | Static assistant UI only; no backend AI provider calls/routes or persisted AI conversation model. |
| Analytics/productivity | Overview/activity UI and APIs exist; no dedicated analytics/dashboard domain is evident. |
| GitHub integration | Not implemented. |
| Deployment/QA | No Docker/CI/deployment configuration or pinned backend dependency manifest found. |

## 9. Current working-tree context (important)

This repository is **not clean**. Do not reset, checkout, or overwrite the
existing changes. At this snapshot, uncommitted work is concentrated around
accounts, workspaces, projects, tasks, notifications, audit events, the
frontend feature pages/layouts, and these new paths:

```text
backend/api/v1/activity/
backend/api/v1/files/
backend/apps/audit/migrations/0003_*.py
backend/apps/audit/migrations/0004_*.py
frontend/src/api/activity.api.js
frontend/src/api/file.api.js
frontend/src/components/common/ActivityFeed.jsx
frontend/src/components/common/SearchInput.jsx
frontend/src/components/ui/ConfirmDialog.jsx
frontend/src/pages/Auth/ForgotPassword.jsx
frontend/src/pages/Auth/ResetPassword.jsx
frontend/src/pages/Projects/components/Milestones.jsx
```

Before modifying a related area, inspect `git status --short` and `git diff`
for the relevant files. The uncommitted changes look like active feature work,
not generated artifacts.

## 10. Known drift, gaps, and hazards

1. **Do not trust the root README's endpoint list or "supported features"
   checklist without checking route/source code.** It advertises endpoints and
   real-time/AI features that are not registered/connected in the current app.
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
6. **Chat MVP (Phases 0–6) is complete and verified.** All 18 backend
   communications tests pass (models, services, lifecycle, REST pagination, and
   WebSocket auth/delivery) and the frontend chat files pass ESLint and
   `npm run build`. Ensure Redis is running at `REDIS_URL` and serve via ASGI
   (`daphne` / `runserver`) for multi-worker real-time delivery.
7. **Tests are sparse.** The only discovered explicit test coverage was two
   workspace invitation/notification tests. Add focused service/API tests as
   features change.

## 11. Validation snapshot

- `npm run build` in `frontend/` passed on this snapshot.
- Vite warned that browser data is stale and emitted one minified JS chunk over
  500 kB; neither blocked the build.
- Backend checks/tests were not executable in the available Python environment
  because Django was not installed. This is an environment/dependency-manifest
  blocker, not a claim that backend code fails its own tests.

## 12. Suggested next implementation order

1. Stabilize the foundation: create a pinned backend dependency manifest,
   document the supported local database, add a bootstrap command, then run
   migrations/checks/tests in a clean environment.
2. Finish the existing task vertical: decide whether task update/comments/
   subtasks and Kanban are required next, then add matching routes, service
   authorization, frontend clients, and tests.
3. Add real-time delivery to chat (Phase 5): wire WebSockets via Channels + Redis
   onto the existing REST-backed `Chats.jsx` and `chatStore.js`, reusing the
   service-layer validation and adding reconnect/REST refetch fallback.
4. Add collaborative documents as a separate versioned domain; do not overload
   the generic `File` model to mean collaborative editing.
5. Add AI behind an explicit backend boundary with provider configuration,
   workspace file-access authorization, persistence/audit behavior, and tests;
   then connect `AiAssistant.jsx`.
6. Add analytics and GitHub integration only after the event/activity data and
   real-time workflows are reliable.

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
