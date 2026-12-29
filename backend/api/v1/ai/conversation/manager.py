"""Conversation Manager: manages AI sessions and turns using existing communications models."""

from abc import ABC, abstractmethod
from typing import Any
from uuid import UUID


class BaseConversationManager(ABC):
    """Persists and retrieves AI conversation history without duplicating models."""

    @abstractmethod
    def get_or_create_session(
        self,
        user_id: UUID,
        workspace_id: UUID,
        conversation_id: UUID | None = None,
    ) -> Any:
        """Resolve an authorized AI conversation session."""

    @abstractmethod
    def get_history(self, conversation_id: UUID, user_id: UUID, limit: int = 20) -> list[Any]:
        """Return recent turns for the requester-owned AI conversation."""

    @abstractmethod
    def append_turn(
        self,
        conversation_id: UUID,
        user_id: UUID,
        user_prompt: str,
        assistant_reply: str,
    ) -> tuple[Any, Any]:
        """Persist the user and assistant messages atomically."""
