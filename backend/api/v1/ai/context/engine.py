"""AI Context Engine: coordinates retrieval, permission filtering, and building."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class ContextScope:
    """Target scope for assembling AI context."""

    user_id: UUID
    workspace_id: UUID
    project_id: UUID | None = None
    task_id: UUID | None = None
    conversation_id: UUID | None = None


class BaseContextEngine(ABC):
    """Coordinates Retriever -> Permission Filter -> Context Builder."""

    @abstractmethod
    def build_context(self, scope: ContextScope, query: str) -> dict[str, Any]:
        """Return sanitized, prompt-ready context for the requested scope."""
