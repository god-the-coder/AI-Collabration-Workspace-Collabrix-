"""Context Retriever: coordinates modular domain retrievers selectively."""

import logging
from abc import ABC, abstractmethod
from typing import Any, Callable

from .engine import ContextScope
from .retrievers import (
    ActivityRetriever,
    ConversationRetriever,
    ProjectRetriever,
    TaskRetriever,
    UserRetriever,
    WorkspaceRetriever,
)

logger = logging.getLogger(__name__)

_MEMBER_KEYWORDS = ("member", "team", "role", "who", "assignee", "owner")
_PROJECT_KEYWORDS = ("project", "milestone", "deadline", "roadmap", "overview")
_TASK_KEYWORDS = ("task", "todo", "overdue", "priority", "due", "progress", "work", "overview")
_COMMENT_KEYWORDS = ("comment", "feedback", "note", "reply")
_ACTIVITY_KEYWORDS = ("activity", "activities", "audit", "history", "log", "happened")
_CHAT_KEYWORDS = ("chat", "message", "conversation", "discuss", "said", "summary")


class BaseContextRetriever(ABC):
    """Fetches candidate records from existing Django domain models."""

    @abstractmethod
    def retrieve(self, scope: ContextScope, query: str) -> dict[str, list[Any]]:
        """Query relevant Collabrix data sources for the given scope and query."""


class ContextRetriever(BaseContextRetriever):
    """Centralized retrieval coordinator using selective keyword and entity routing."""

    def retrieve(self, scope: ContextScope, query: str) -> dict[str, list[Any]]:
        normalized_query = (query or "").strip().lower()

        wants_members = self._has_any(normalized_query, _MEMBER_KEYWORDS)
        wants_projects = (
            scope.project_id is not None
            or self._has_any(normalized_query, _PROJECT_KEYWORDS)
        )
        wants_tasks = (
            scope.task_id is not None
            or scope.project_id is not None
            or self._has_any(normalized_query, _TASK_KEYWORDS)
        )
        wants_comments = (
            scope.task_id is not None
            or self._has_any(normalized_query, _COMMENT_KEYWORDS)
        )
        wants_activities = self._has_any(normalized_query, _ACTIVITY_KEYWORDS)
        wants_chats = (
            scope.conversation_id is not None
            or self._has_any(normalized_query, _CHAT_KEYWORDS)
        )

        # If no specific domain keyword matched, fetch a lightweight overview of projects + tasks.
        if not any(
            (wants_members, wants_projects, wants_tasks, wants_comments, wants_activities, wants_chats)
        ):
            wants_projects = True
            wants_tasks = True

        user_items = self._safe_call(
            "user", lambda: UserRetriever.retrieve(scope, query), []
        )
        ws_bundle = self._safe_call(
            "workspace",
            lambda: WorkspaceRetriever.retrieve(
                scope, query, include_members=wants_members
            ),
            {"workspace": [], "members": []},
        )

        projects: list[Any] = []
        if wants_projects:
            projects = self._safe_call(
                "projects", lambda: ProjectRetriever.retrieve(scope, query), []
            )

        tasks: list[Any] = []
        comments: list[Any] = []
        if wants_tasks or wants_comments:
            task_bundle = self._safe_call(
                "tasks",
                lambda: TaskRetriever.retrieve(
                    scope, query, include_comments=wants_comments
                ),
                {"tasks": [], "comments": []},
            )
            tasks = task_bundle.get("tasks", [])
            comments = task_bundle.get("comments", [])

        activities: list[Any] = []
        if wants_activities:
            activities = self._safe_call(
                "activities", lambda: ActivityRetriever.retrieve(scope, query), []
            )

        conversations: list[Any] = []
        if wants_chats:
            conversations = self._safe_call(
                "conversations",
                lambda: ConversationRetriever.retrieve(scope, query),
                [],
            )

        members = ws_bundle.get("members", [])
        if not any((members, projects, tasks, comments, activities, conversations)):
            if not wants_projects:
                projects = self._safe_call(
                    "projects", lambda: ProjectRetriever.retrieve(scope, query), []
                )
            if not (wants_tasks or wants_comments):
                task_bundle = self._safe_call(
                    "tasks",
                    lambda: TaskRetriever.retrieve(scope, query, include_comments=False),
                    {"tasks": [], "comments": []},
                )
                tasks = task_bundle.get("tasks", [])
            if not wants_members:
                members_bundle = self._safe_call(
                    "workspace_members",
                    lambda: WorkspaceRetriever.retrieve(scope, query, include_members=True),
                    {"members": []},
                )
                members = members_bundle.get("members", [])

        return {
            "user": user_items,
            "workspace": ws_bundle.get("workspace", []),
            "members": members,
            "projects": projects,
            "tasks": tasks,
            "comments": comments,
            "activities": activities,
            "conversations": conversations,
        }

    @staticmethod
    def _has_any(text: str, keywords: tuple[str, ...]) -> bool:
        return any(kw in text for kw in keywords)

    @staticmethod
    def _safe_call(source_name: str, fn: Callable[[], Any], default: Any) -> Any:
        try:
            return fn()
        except Exception:
            logger.exception("AI context retrieval failed for source '%s'", source_name)
            return default
