"""Configurable embedding provider interface and service."""

import json
import socket
import urllib.error
import urllib.request
from abc import ABC, abstractmethod

from django.conf import settings

from api.v1.ai.exceptions import (
    AIConfigurationError,
    AIProviderError,
    AITimeoutError,
)


class BaseEmbeddingProvider(ABC):
    """Abstract contract for text embedding providers."""

    model_name: str

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for a batch of text strings."""


class OpenAICompatibleEmbeddingProvider(BaseEmbeddingProvider):
    """OpenAI-compatible /embeddings adapter."""

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "text-embedding-3-small",
        base_url: str = "https://api.openai.com/v1",
        timeout: int = 25,
    ):
        cleaned_key = (api_key or "").strip()
        if not cleaned_key or cleaned_key in {"your_openai_api_key", "your_groq_key"}:
            raise AIConfigurationError("AI_EMBEDDING_API_KEY is not configured.")
        self.api_key = cleaned_key
        self.model_name = (model_name or "text-embedding-3-small").strip()
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.timeout = max(1, int(timeout))

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        body = json.dumps(
            {"model": self.model_name, "input": texts}
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/embeddings",
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "Collabrix-AI/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            items = sorted(data.get("data", []), key=lambda item: item.get("index", 0))
            vectors = [item["embedding"] for item in items]
            if len(vectors) != len(texts):
                raise AIProviderError("Embedding count mismatch from provider.")
            return vectors
        except urllib.error.HTTPError as exc:
            raise AIProviderError(
                f"Embedding API returned HTTP {exc.code}.",
                status_code=exc.code,
            ) from exc
        except (TimeoutError, socket.timeout) as exc:
            raise AITimeoutError("Embedding API request timed out.") from exc
        except (urllib.error.URLError, ValueError, KeyError, TypeError) as exc:
            raise AIProviderError("Failed to generate embeddings.") from exc


def get_embedding_provider() -> BaseEmbeddingProvider:
    provider = getattr(settings, "AI_EMBEDDING_PROVIDER", "openai_compatible")
    normalized = (provider or "").strip().lower()
    if normalized == "openai_compatible":
        return OpenAICompatibleEmbeddingProvider(
            api_key=getattr(settings, "AI_EMBEDDING_API_KEY", ""),
            model_name=getattr(settings, "AI_EMBEDDING_MODEL", "text-embedding-3-small"),
            base_url=getattr(settings, "AI_EMBEDDING_BASE_URL", "https://api.openai.com/v1"),
            timeout=getattr(settings, "AI_REQUEST_TIMEOUT", 25),
        )
    raise AIConfigurationError(f"Unsupported embedding provider: '{provider}'.")


class EmbeddingService:
    """Provider-agnostic embedding service."""

    def __init__(self, provider: BaseEmbeddingProvider | None = None):
        self._provider = provider

    @property
    def provider(self) -> BaseEmbeddingProvider:
        if self._provider is None:
            self._provider = get_embedding_provider()
        return self._provider

    @property
    def model_name(self) -> str:
        return self.provider.model_name

    def embed_documents(self, chunks: list[str]) -> list[list[float]]:
        return self.provider.embed_texts(chunks)

    def embed_query(self, query: str) -> list[float]:
        cleaned = (query or "").strip()
        if not cleaned:
            raise ValueError("Query cannot be empty.")
        vectors = self.provider.embed_texts([cleaned])
        return vectors[0]
