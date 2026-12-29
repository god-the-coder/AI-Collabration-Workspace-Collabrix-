"""Data-access service for Workspace/Project Activity (EventLog) context."""

from typing import Any
from uuid import UUID

from django.db.models import Q

from apps.audit.models import EventLog
from apps.workspaces.models import WorkspaceMember


class ActivityDataSource:
    """Reads recent audit/activity events scoped to an authorized workspace."""

    @staticmethod
    def list_activities(
        user_id: UUID,
        workspace_id: UUID,
        *,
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
            EventLog.objects
            .select_related("actor", "project")
            .filter(workspace_id=workspace_id)
            .filter(Q(project__isnull=True) | Q(project__is_deleted=False))
            .only(
                "id",
                "event_type",
                "title",
                "description",
                "resource_type",
                "created_at",
                "actor__username",
                "project__id",
                "project__name",
            )
        )
        if project_id is not None:
            qs = qs.filter(project_id=project_id)

        events = qs.order_by("-created_at")[: max(1, limit)]
        return [
            {
                "id": str(e.id),
                "event_type": e.event_type,
                "title": e.title,
                "description": e.description,
                "resource_type": e.resource_type,
                "actor_username": e.actor.username if e.actor else None,
                "project_id": str(e.project.id) if e.project else None,
                "project_name": e.project.name if e.project else None,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ]
