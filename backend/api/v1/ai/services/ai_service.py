"""AI Service: executes normalized requests through a configured BaseAIProvider."""

from abc import ABC, abstractmethod
from typing import Any


class BaseAIService(ABC):
    """Business-facing AI execution service decoupled from concrete LLM SDKs."""

    @abstractmethod
    def run(
        self,
        prompt: str,
        context: dict[str, Any],
        history: list[dict[str, str]],
    ) -> str:
        """Generate an assistant response using the injected provider."""
