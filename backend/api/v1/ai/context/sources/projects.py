"""Data-access service for Projects context (excludes deleted projects)."""

from typing import Any
from uuid import UUID

from apps.projects.models import Project
from apps.workspaces.models import WorkspaceMember


class ProjectDataSource:
    """Reads non-deleted projects within an authorized workspace."""

    @staticmethod
    def list_projects(
        user_id: UUID,
        workspace_id: UUID,
        *,
        project_id: UUID | None = None,
        include_archived: bool = False,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        is_member = WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user_id=user_id,
        ).exists()
        if not is_member:
            return []

        qs = (
            Project.objects
            .select_related("owner")
            .filter(workspace_id=workspace_id, is_deleted=False)
            .only(
                "id",
                "name",
                "description",
                "status",
                "start_date",
                "due_date",
                "is_archived",
                "owner__username",
            )
        )
        if not include_archived:
            qs = qs.filter(is_archived=False)
        if project_id is not None:
            qs = qs.filter(id=project_id)

        projects = qs.order_by("-updated_at")[: max(1, limit)]
        return [
            {
                "id": str(p.id),
                "name": p.name,
                "description": p.description or "",
                "status": p.status,
                "start_date": p.start_date.isoformat() if p.start_date else None,
                "due_date": p.due_date.isoformat() if p.due_date else None,
                "is_archived": p.is_archived,
                "owner_username": p.owner.username if p.owner else None,
            }
            for p in projects
        ]
