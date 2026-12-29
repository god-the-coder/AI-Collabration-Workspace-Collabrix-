"""Base AI Provider contract: isolates external LLM APIs from business logic."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProviderRequest:
    """Normalized model-agnostic completion request."""

    system_prompt: str
    messages: list[dict[str, str]]
    context: dict[str, Any]


@dataclass(frozen=True)
class ProviderResponse:
    """Normalized model-agnostic completion response."""

    content: str
    provider_name: str
    model_name: str
    usage: dict[str, int] | None = None


class BaseAIProvider(ABC):
    """Abstract adapter implemented by concrete provider integrations in later phases."""

    @abstractmethod
    def generate(self, request: ProviderRequest) -> ProviderResponse:
        """Execute a completion request against an AI provider."""
