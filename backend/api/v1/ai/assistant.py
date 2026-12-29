"""AI Assistant orchestration layer."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class AssistantRequest:
    """Incoming request payload passed to the AI Assistant."""

    user_id: UUID
    workspace_id: UUID
    prompt: str
    conversation_id: UUID | None = None
    project_id: UUID | None = None
    task_id: UUID | None = None


@dataclass(frozen=True)
class AssistantResponse:
    """Normalized response returned by the AI Assistant."""

    conversation_id: UUID
    content: str
    metadata: dict[str, Any]


class BaseAIAssistant(ABC):
    """Coordinates conversation state, context assembly, and AI execution."""

    @abstractmethod
    def handle_request(self, request: AssistantRequest) -> AssistantResponse:
        """Process a user prompt within an authorized workspace scope."""
