"""Data-access service for Tasks context."""

from typing import Any
from uuid import UUID

from django.db.models import Q

from apps.tasks.models import Task
from apps.workspaces.models import WorkspaceMember


class TaskDataSource:
    """Reads tasks scoped to an authorized workspace and optional project."""

    @staticmethod
    def list_tasks(
        user_id: UUID,
        workspace_id: UUID,
        *,
        project_id: UUID | None = None,
        task_id: UUID | None = None,
        limit: int = 40,
    ) -> list[dict[str, Any]]:
        is_member = WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user_id=user_id,
        ).exists()
        if not is_member:
            return []

        qs = (
            Task.objects
            .select_related("project", "assignee", "created_by", "milestone")
            .filter(workspace_id=workspace_id)
            .filter(Q(project__isnull=True) | Q(project__is_deleted=False))
            .only(
                "id",
                "title",
                "description",
                "priority",
                "status",
                "due_date",
                "completed_at",
                "updated_at",
                "project__id",
                "project__name",
                "assignee__username",
                "created_by__username",
                "milestone__title",
            )
        )
        if project_id is not None:
            qs = qs.filter(project_id=project_id)
        if task_id is not None:
            qs = qs.filter(id=task_id)

        tasks = qs.order_by("-updated_at")[: max(1, limit)]
        return [
            {
                "id": str(t.id),
                "title": t.title,
                "description": t.description or "",
                "priority": t.priority,
                "status": t.status,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "completed_at": t.completed_at.isoformat() if t.completed_at else None,
                "project_id": str(t.project.id) if t.project else None,
                "project_name": t.project.name if t.project else None,
                "assignee_username": t.assignee.username if t.assignee else None,
                "created_by_username": t.created_by.username if t.created_by else None,
                "milestone_title": t.milestone.title if t.milestone else None,
            }
            for t in tasks
        ]
