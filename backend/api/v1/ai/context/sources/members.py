"""Data-access service for Workspace Members context."""

from typing import Any
from uuid import UUID

from apps.workspaces.models import WorkspaceMember


class WorkspaceMemberDataSource:
    """Reads active workspace members for an authorized requester."""

    @staticmethod
    def list_members(
        user_id: UUID,
        workspace_id: UUID,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        is_member = WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user_id=user_id,
        ).exists()
        if not is_member:
            return []

        members = (
            WorkspaceMember.objects
            .select_related("user")
            .filter(workspace_id=workspace_id, user__is_active=True)
            .only(
                "id",
                "role",
                "user__id",
                "user__username",
                "user__first_name",
                "user__last_name",
            )
            .order_by("joined_at")[: max(1, limit)]
        )

        results: list[dict[str, Any]] = []
        for member in members:
            full_name = " ".join(
                part
                for part in (member.user.first_name, member.user.last_name)
                if part
            ).strip()
            results.append(
                {
                    "user_id": str(member.user.id),
                    "username": member.user.username,
                    "name": full_name or member.user.username,
                    "role": member.role,
                }
            )
        return results
