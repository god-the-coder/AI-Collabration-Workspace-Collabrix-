"""AI Service: centralized, provider-agnostic execution layer."""

from abc import ABC, abstractmethod
from typing import Any

from ..providers.base import BaseAIProvider, ProviderRequest, ProviderResponse
from ..providers.factory import get_ai_provider

DEFAULT_SYSTEM_PROMPT = (
    "You are Collabrix AI, a concise and helpful workspace assistant."
)


class BaseAIService(ABC):
    """Business-facing AI execution service decoupled from concrete LLM SDKs."""

    @abstractmethod
    def run(
        self,
        prompt: str,
        context: dict[str, Any] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        """Generate an assistant response using the injected provider."""


class AIService(BaseAIService):
    """Centralized AI service delegating completion calls to a BaseAIProvider."""

    def __init__(self, provider: BaseAIProvider | None = None):
        self._provider = provider

    @property
    def provider(self) -> BaseAIProvider:
        if self._provider is None:
            self._provider = get_ai_provider()
        return self._provider

    def generate_response(
        self,
        prompt: str,
        *,
        context: dict[str, Any] | None = None,
        history: list[dict[str, str]] | None = None,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        temperature: float = 0.3,
        max_tokens: int | None = None,
    ) -> ProviderResponse:
        cleaned_prompt = (prompt or "").strip()
        if not cleaned_prompt:
            raise ValueError("Prompt cannot be empty.")

        messages: list[dict[str, str]] = []
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": cleaned_prompt})

        request = ProviderRequest(
            system_prompt=system_prompt,
            messages=messages,
            context=context or {},
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return self.provider.generate(request)

    def run(
        self,
        prompt: str,
        context: dict[str, Any] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        response = self.generate_response(
            prompt=prompt,
            context=context,
            history=history,
        )
        return response.content
