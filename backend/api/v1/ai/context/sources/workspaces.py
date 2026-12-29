"""Data-access service for Workspace and WorkspaceSetting context."""

from typing import Any
from uuid import UUID

from apps.workspaces.models import WorkspaceMember


class WorkspaceDataSource:
    """Reads authorized workspace metadata and AI settings."""

    @staticmethod
    def get_workspace_context(user_id: UUID, workspace_id: UUID) -> dict[str, Any] | None:
        membership = (
            WorkspaceMember.objects
            .select_related("workspace", "workspace__setting_for_workspace")
            .filter(workspace_id=workspace_id, user_id=user_id)
            .only(
                "id",
                "role",
                "workspace__id",
                "workspace__name",
                "workspace__description",
                "workspace__setting_for_workspace__ai_enabled",
                "workspace__setting_for_workspace__ai_file_access_enabled",
            )
            .first()
        )
        if membership is None:
            return None

        workspace = membership.workspace
        ws_settings = getattr(workspace, "setting_for_workspace", None)
        return {
            "id": str(workspace.id),
            "name": workspace.name,
            "description": workspace.description or "",
            "requester_role": membership.role,
            "ai_enabled": bool(ws_settings.ai_enabled) if ws_settings else True,
            "ai_file_access_enabled": (
                bool(ws_settings.ai_file_access_enabled) if ws_settings else False
            ),
        }
