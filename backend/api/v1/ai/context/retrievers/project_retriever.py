"""Modular retriever for Project context."""

from typing import Any

from ..engine import ContextScope
from ..sources import ProjectDataSource


class ProjectRetriever:
    """Retrieves relevant workspace projects based on scope and query terms."""

    @staticmethod
    def retrieve(
        scope: ContextScope,
        query: str = "",
        *,
        limit: int = 15,
    ) -> list[dict[str, Any]]:
        projects = ProjectDataSource.list_projects(
            scope.user_id,
            scope.workspace_id,
            project_id=scope.project_id,
            limit=limit,
        )
        if not projects or scope.project_id is not None:
            return projects

        terms = [t for t in query.lower().split() if len(t) > 2]
        if not terms:
            return projects

        matched = [
            p
            for p in projects
            if any(
                term in (p.get("name", "") + " " + p.get("description", "")).lower()
                for term in terms
            )
        ]
        return matched if matched else projects[:5]
