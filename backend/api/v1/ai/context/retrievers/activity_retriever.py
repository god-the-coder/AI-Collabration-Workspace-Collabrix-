"""Modular retriever for Workspace/Project Activity context."""

from typing import Any

from ..engine import ContextScope
from ..sources import ActivityDataSource


class ActivityRetriever:
    """Retrieves recent activity events scoped to the workspace or project."""

    @staticmethod
    def retrieve(
        scope: ContextScope,
        query: str = "",
        *,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        return ActivityDataSource.list_activities(
            scope.user_id,
            scope.workspace_id,
            project_id=scope.project_id,
            limit=limit,
        )
