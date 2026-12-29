"""Modular retriever for Workspace and WorkspaceMember context."""

from typing import Any

from ..engine import ContextScope
from ..sources import WorkspaceDataSource, WorkspaceMemberDataSource


class WorkspaceRetriever:
    """Retrieves workspace metadata and optionally workspace members."""

    @staticmethod
    def retrieve(
        scope: ContextScope,
        query: str = "",
        *,
        include_members: bool = False,
        member_limit: int = 25,
    ) -> dict[str, list[dict[str, Any]]]:
        workspace = WorkspaceDataSource.get_workspace_context(
            scope.user_id,
            scope.workspace_id,
        )
        if workspace is None:
            return {"workspace": [], "members": []}

        members: list[dict[str, Any]] = []
        if include_members:
            members = WorkspaceMemberDataSource.list_members(
                scope.user_id,
                scope.workspace_id,
                limit=member_limit,
            )
        return {"workspace": [workspace], "members": members}
