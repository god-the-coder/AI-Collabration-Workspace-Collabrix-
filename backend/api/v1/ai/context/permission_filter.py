"""Permission Filter: enforces workspace, project, and chat access boundaries."""

from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID


class BasePermissionFilter(ABC):
    """Filters retrieved domain objects so a user never leaks unauthorized data."""

    @abstractmethod
    def filter_candidates(
        self,
        user_id: UUID,
        workspace_id: UUID,
        candidates: dict[str, list[Any]],
    ) -> dict[str, list[Any]]:
        """Remove any record the requesting user is not authorized to view."""
