"""Provider factory: selects and configures the active AI provider from settings."""

from django.conf import settings

from ..exceptions import AIConfigurationError
from ..integrations.groq_provider import GroqProvider
from .base import BaseAIProvider


def get_ai_provider(provider_name: str | None = None) -> BaseAIProvider:
    """Instantiate the configured AI provider without exposing SDK details."""
    selected = (
        provider_name
        if provider_name is not None
        else getattr(settings, "AI_PROVIDER", "groq")
    )
    normalized = (selected or "").strip().lower()

    if normalized == "groq":
        return GroqProvider(
            api_key=getattr(settings, "GROQ_API_KEY", ""),
            model=getattr(settings, "GROQ_MODEL", "llama-3.3-70b-versatile"),
            base_url=getattr(settings, "GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
            timeout=getattr(settings, "AI_REQUEST_TIMEOUT", 25),
            max_retries=getattr(settings, "AI_MAX_RETRIES", 2),
        )

    raise AIConfigurationError(f"Unsupported AI provider: '{selected}'.")
