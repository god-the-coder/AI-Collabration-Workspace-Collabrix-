# Collabrix AI — Phase 1: AI Architecture & Foundation

> **Status:** Phase 1 (Architecture & Foundation). Defines component contracts,
> data sources, permission boundaries, and request-to-response flow without
> implementing concrete provider SDKs, RAG, or new AI endpoints.

---

## 1. Architecture Overview

Collabrix AI sits in `backend/api/v1/ai/` as a modular, provider-independent
layer on top of the existing **Django + DRF + PostgreSQL** monolith. It reads
from existing domain models in `backend/apps/*` without duplicating tables and
keeps external LLM provider adapters isolated behind `BaseAIProvider`.

### Folder Structure

```text
backend/api/v1/ai/
├── __init__.py
├── ARCHITECTURE.md            # Phase 1 architecture & contracts
├── assistant.py               # BaseAIAssistant (request orchestrator)
├── context/
│   ├── __init__.py
│   ├── engine.py              # BaseContextEngine (retrieve -> filter -> build)
│   ├── retriever.py           # BaseContextRetriever (reads existing ORM models)
│   ├── permission_filter.py   # BasePermissionFilter (enforces access rules)
│   └── builder.py             # BaseContextBuilder (shapes prompt-ready payload)
├── conversation/
│   ├── __init__.py
│   └── manager.py             # BaseConversationManager (session & turn lifecycle)
├── providers/
│   ├── __init__.py
│   └── base.py                # BaseAIProvider (model/SDK-agnostic adapter)
└── services/
    ├── __init__.py
    └── ai_service.py          # BaseAIService (executes via BaseAIProvider)
```

---

## 2. Component Responsibilities

| Component | Module | Responsibility |
| --- | --- | --- |
| **AI Assistant** | `assistant.py` (`BaseAIAssistant`) | Entry-point orchestrator. Validates workspace AI eligibility (`WorkspaceSetting.ai_enabled`), loads conversation history via `ConversationManager`, requests sanitized context from `ContextEngine`, invokes `AIService`, and persists the new turn. |
| **AI Context Engine** | `context/engine.py` (`BaseContextEngine`) | Coordinates the 3-stage context pipeline (`Retriever` -> `PermissionFilter` -> `Builder`) for a `ContextScope` (`user_id`, `workspace_id`, optional `project_id`, `task_id`, `conversation_id`). |
| **Context Retriever** | `context/retriever.py` (`BaseContextRetriever`) | Queries existing Django ORM models (`accounts`, `workspaces`, `projects`, `tasks`, `audit`, `communications`) to gather candidate records relevant to the query/scope. |
| **Permission Filter** | `context/permission_filter.py` (`BasePermissionFilter`) | Enforces strict RBAC and membership checks on every retrieved candidate so unauthorized records are dropped before reaching `ContextBuilder` or any LLM prompt. |
| **Context Builder** | `context/builder.py` (`BaseContextBuilder`) | Serializes, deduplicates, and size-bounds authorized records into a clean, provider-agnostic context dictionary (no raw ORM instances or sensitive fields). |
| **AI Service** | `services/ai_service.py` (`BaseAIService`) | Assembles the system instruction, context, and history into a `ProviderRequest` and delegates execution to the injected `BaseAIProvider`. |
| **Conversation Manager** | `conversation/manager.py` (`BaseConversationManager`) | Manages requester-private AI sessions and message turns using existing `communications` models (`Conversation`, `AIMessage`, `ConversationSummary`). |

---

## 3. Existing Collabrix Data Sources (No Duplicated Models)

| Data Source | Django App & Model(s) | Fields / Purpose Used by AI Context |
| --- | --- | --- |
| **User** | `apps.accounts.models.UserModel` | `id`, `username`, `first_name`, `last_name` (identity, attribution, greeting). |
| **Workspace** | `apps.workspaces.models.Workspace`, `WorkspaceSetting` | `id`, `name`, `description`, `ai_enabled`, `ai_file_access_enabled`. |
| **Members** | `apps.workspaces.models.WorkspaceMember`, `apps.projects.models.ProjectMember` | `user_id`, `role` (`OWNER`/`ADMIN`/`MEMBER`), membership verification. |
| **Projects** | `apps.projects.models.Project`, `Milestone` | `id`, `name`, `description`, `status`, `due_date`, `is_archived`, milestones. |
| **Tasks** | `apps.tasks.models.Task` | `id`, `title`, `description`, `priority`, `status`, `due_date`, `completed_at`, `assignee_id`, `parent_task_id`. |
| **Comments** | `apps.tasks.models.TaskComment` | `id`, `task_id`, `author_id`, `content`, `created_at`, `edited_at`. |
| **Activities** | `apps.audit.models.EventLog` | `event_type`, `title`, `description`, `resource_type`, `metadata`, `created_at`. |
| **Chat** | `apps.communications.models.Conversation`, `Message`, `ConversationParticipant` | Non-deleted messages (`is_deleted=False`), conversation type/scope, participant membership. |

---

## 4. Permission Boundaries & Data-Access Rules

1. **Workspace Gate:** The requesting user must be an active `WorkspaceMember` of `workspace_id`, and `WorkspaceSetting.ai_enabled` must be `True`.
2. **Project Scope:** Project records, milestones, project tasks, and project-scoped `EventLog` entries are accessible only if the user is a `WorkspaceMember` (or `ProjectMember` for the target project) and the project belongs to `workspace_id`.
3. **Task & Comment Scope:** Tasks and `TaskComment` records are scoped strictly to `task.workspace_id == workspace_id` and require workspace/project membership.
4. **Chat Scope:** `Message` records are included only when `is_deleted=False`, `conversation.workspace_id == workspace_id`, and the user is an active `ConversationParticipant` (never leak private DMs or other workspaces' chats).
5. **Private AI Sessions:** AI conversations (`AIMessage`) and generated `ConversationSummary` records are strictly requester-private (`user_id` must match the session owner).
6. **Field Minimization:** Never include `password`, session tokens, `email_verification_tokens`, `password_reset_tokens`, or raw `Workspace`/`User` secrets in context payloads.

---

## 5. Request-to-Response Architecture

```text
DRF View (authenticated request.user)
   │
   ▼
BaseAIAssistant.handle_request(AssistantRequest)
   ├──► 1. BaseConversationManager.get_or_create_session() & get_history()
   │
   ├──► 2. BaseContextEngine.build_context(ContextScope, prompt)
   │         ├──► BaseContextRetriever.retrieve()          [Django ORM]
   │         ├──► BasePermissionFilter.filter_candidates() [Membership & RBAC]
   │         └──► BaseContextBuilder.build()               [Bounded JSON/Dict]
   │
   ├──► 3. BaseAIService.run(prompt, context, history)
   │         └──► BaseAIProvider.generate(ProviderRequest) [External LLM SDK]
   │
   └──► 4. BaseConversationManager.append_turn()           [Persist Turn]
   │
   ▼
AssistantResponse ──► DRF Serializer ──► HTTP JSON Response
```
