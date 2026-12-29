"""Modular retriever for Task and TaskComment context."""

from typing import Any

from ..engine import ContextScope
from ..sources import TaskCommentDataSource, TaskDataSource


class TaskRetriever:
    """Retrieves relevant tasks and optionally their comments."""

    @staticmethod
    def retrieve(
        scope: ContextScope,
        query: str = "",
        *,
        include_comments: bool = False,
        task_limit: int = 20,
        comment_limit: int = 15,
    ) -> dict[str, list[dict[str, Any]]]:
        tasks = TaskDataSource.list_tasks(
            scope.user_id,
            scope.workspace_id,
            project_id=scope.project_id,
            task_id=scope.task_id,
            limit=task_limit,
        )

        if tasks and scope.task_id is None:
            terms = [t for t in query.lower().split() if len(t) > 2]
            if terms:
                matched = [
                    t
                    for t in tasks
                    if any(
                        term
                        in (
                            t.get("title", "")
                            + " "
                            + t.get("description", "")
                            + " "
                            + (t.get("status") or "")
                            + " "
                            + (t.get("priority") or "")
                        ).lower()
                        for term in terms
                    )
                ]
                if matched:
                    tasks = matched

        comments: list[dict[str, Any]] = []
        if include_comments or scope.task_id is not None:
            comments = TaskCommentDataSource.list_comments(
                scope.user_id,
                scope.workspace_id,
                task_id=scope.task_id,
                project_id=scope.project_id,
                limit=comment_limit,
            )

        return {"tasks": tasks, "comments": comments}
