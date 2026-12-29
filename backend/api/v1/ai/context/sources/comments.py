"""Data-access service for Task Comments context."""

from typing import Any
from uuid import UUID

from django.db.models import Q

from apps.tasks.models import TaskComment
from apps.workspaces.models import WorkspaceMember


class TaskCommentDataSource:
    """Reads task comments scoped to an authorized workspace and optional task."""

    @staticmethod
    def list_comments(
        user_id: UUID,
        workspace_id: UUID,
        *,
        task_id: UUID | None = None,
        project_id: UUID | None = None,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        is_member = WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user_id=user_id,
        ).exists()
        if not is_member:
            return []

        qs = (
            TaskComment.objects
            .select_related("author", "task")
            .filter(task__workspace_id=workspace_id)
            .filter(Q(task__project__isnull=True) | Q(task__project__is_deleted=False))
            .only(
                "id",
                "content",
                "created_at",
                "edited_at",
                "author__username",
                "task__id",
                "task__title",
            )
        )
        if task_id is not None:
            qs = qs.filter(task_id=task_id)
        if project_id is not None:
            qs = qs.filter(task__project_id=project_id)

        comments = qs.order_by("-created_at")[: max(1, limit)]
        return [
            {
                "id": str(c.id),
                "task_id": str(c.task.id),
                "task_title": c.task.title,
                "author_username": c.author.username if c.author else None,
                "content": c.content,
                "created_at": c.created_at.isoformat(),
                "edited_at": c.edited_at.isoformat() if c.edited_at else None,
            }
            for c in comments
        ]
