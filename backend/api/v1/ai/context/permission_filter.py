"""Permission Filter: enforces workspace, project, and chat access boundaries."""

from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID

from django.db.models import Q

from apps.accounts.models import UserModel
from apps.audit.models import EventLog
from apps.communications.models import ConversationParticipant, Message
from apps.projects.models import Project
from apps.tasks.models import Task
from apps.workspaces.models import WorkspaceMember, WorkspaceSetting

_EMPTY_CONTEXT: dict[str, list[Any]] = {
    "user": [],
    "workspace": [],
    "members": [],
    "projects": [],
    "tasks": [],
    "comments": [],
    "activities": [],
    "conversations": [],
}


def empty_context_dict() -> dict[str, list[Any]]:
    return {key: [] for key in _EMPTY_CONTEXT}


class BasePermissionFilter(ABC):
    """Filters retrieved domain objects so a user never leaks unauthorized data."""

    @abstractmethod
    def filter_candidates(
        self,
        user_id: UUID,
        workspace_id: UUID,
        candidates: dict[str, list[Any]],
    ) -> dict[str, list[Any]]:
        """Remove any record the requesting user is not authorized to view."""


class PermissionFilter(BasePermissionFilter):
    """Backend RBAC and membership filter preventing cross-workspace leakage."""

    def filter_candidates(
        self,
        user_id: UUID,
        workspace_id: UUID,
        candidates: dict[str, list[Any]],
    ) -> dict[str, list[Any]]:
        if not candidates:
            return empty_context_dict()

        user_active = UserModel.objects.filter(id=user_id, is_active=True).exists()
        if not user_active:
            return empty_context_dict()

        is_ws_member = WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user_id=user_id,
        ).exists()
        if not is_ws_member:
            return empty_context_dict()

        ws_setting = (
            WorkspaceSetting.objects
            .filter(workspace_id=workspace_id)
            .only("ai_enabled")
            .first()
        )
        if ws_setting is not None and not ws_setting.ai_enabled:
            return empty_context_dict()

        allowed_member_user_ids = {
            str(uid)
            for uid in WorkspaceMember.objects.filter(
                workspace_id=workspace_id,
                user__is_active=True,
            ).values_list("user_id", flat=True)
        }
        allowed_project_ids = {
            str(pid)
            for pid in Project.objects.filter(
                workspace_id=workspace_id,
                is_deleted=False,
            ).values_list("id", flat=True)
        }
        allowed_task_ids = {
            str(tid)
            for tid in Task.objects.filter(workspace_id=workspace_id)
            .filter(Q(project__isnull=True) | Q(project__is_deleted=False))
            .values_list("id", flat=True)
        }
        allowed_convo_ids = {
            str(cid)
            for cid in ConversationParticipant.objects.filter(
                user_id=user_id,
                conversation__workspace_id=workspace_id,
            ).values_list("conversation_id", flat=True)
        }
        allowed_message_ids = {
            str(mid)
            for mid in Message.objects.filter(
                conversation_id__in=allowed_convo_ids,
                is_deleted=False,
            ).values_list("id", flat=True)
        }
        allowed_activity_ids = {
            str(eid)
            for eid in EventLog.objects.filter(workspace_id=workspace_id)
            .filter(Q(project__isnull=True) | Q(project__is_deleted=False))
            .values_list("id", flat=True)
        }

        user_items = [
            item
            for item in candidates.get("user", [])
            if str(item.get("id")) == str(user_id)
        ]
        workspace_items = [
            item
            for item in candidates.get("workspace", [])
            if str(item.get("id")) == str(workspace_id) and item.get("ai_enabled", True)
        ]
        member_items = [
            item
            for item in candidates.get("members", [])
            if str(item.get("user_id")) in allowed_member_user_ids
        ]
        project_items = [
            item
            for item in candidates.get("projects", [])
            if str(item.get("id")) in allowed_project_ids
        ]
        task_items = [
            item
            for item in candidates.get("tasks", [])
            if str(item.get("id")) in allowed_task_ids
        ]
        comment_items = [
            item
            for item in candidates.get("comments", [])
            if str(item.get("task_id")) in allowed_task_ids
        ]
        activity_items = [
            item
            for item in candidates.get("activities", [])
            if str(item.get("id")) in allowed_activity_ids
            and (
                item.get("project_id") is None
                or str(item.get("project_id")) in allowed_project_ids
            )
        ]
        conversation_items = [
            item
            for item in candidates.get("conversations", [])
            if str(item.get("conversation_id")) in allowed_convo_ids
            and str(item.get("id")) in allowed_message_ids
        ]

        return {
            "user": user_items,
            "workspace": workspace_items,
            "members": member_items,
            "projects": project_items,
            "tasks": task_items,
            "comments": comment_items,
            "activities": activity_items,
            "conversations": conversation_items,
        }
