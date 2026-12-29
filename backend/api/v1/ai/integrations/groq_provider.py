"""Groq provider integration using Groq's OpenAI-compatible Chat Completions API."""

import json
import socket
import time
import urllib.error
import urllib.request
from typing import Any

from ..exceptions import AIConfigurationError, AIProviderError, AITimeoutError
from ..providers.base import BaseAIProvider, ProviderRequest, ProviderResponse

_PLACEHOLDER_KEYS = {"", "your_groq_key", "your-groq-key"}
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class GroqProvider(BaseAIProvider):
    """Adapter for Groq inference API with timeout and retry handling."""

    provider_name = "groq"

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "llama-3.3-70b-versatile",
        base_url: str = "https://api.groq.com/openai/v1",
        timeout: int = 25,
        max_retries: int = 2,
        retry_backoff: float = 0.5,
    ):
        cleaned_key = (api_key or "").strip()
        if cleaned_key in _PLACEHOLDER_KEYS:
            raise AIConfigurationError("GROQ_API_KEY is not configured.")

        self.api_key = cleaned_key
        self.model = (model or "llama-3.3-70b-versatile").strip()
        self.base_url = (base_url or "https://api.groq.com/openai/v1").rstrip("/")
        self.timeout = max(1, int(timeout))
        self.max_retries = max(0, int(max_retries))
        self.retry_backoff = max(0.0, float(retry_backoff))

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        messages = self._build_messages(request)
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens

        body = json.dumps(payload).encode("utf-8")
        url = f"{self.base_url}/chat/completions"

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(
                url,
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
                return self._parse_response(raw)
            except urllib.error.HTTPError as exc:
                status_code = exc.code
                err_detail = self._safe_http_error_message(exc, status_code)
                if status_code in _RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                    last_error = AIProviderError(err_detail, status_code=status_code)
                    self._sleep_before_retry(attempt)
                    continue
                raise AIProviderError(err_detail, status_code=status_code) from exc
            except (TimeoutError, socket.timeout) as exc:
                last_error = exc
                if attempt < self.max_retries:
                    self._sleep_before_retry(attempt)
                    continue
                raise AITimeoutError("Groq API request timed out.") from exc
            except urllib.error.URLError as exc:
                if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                    last_error = exc
                    if attempt < self.max_retries:
                        self._sleep_before_retry(attempt)
                        continue
                    raise AITimeoutError("Groq API request timed out.") from exc
                last_error = exc
                if attempt < self.max_retries:
                    self._sleep_before_retry(attempt)
                    continue
                raise AIProviderError("Failed to connect to Groq API.") from exc

        raise AIProviderError("Groq API request failed.") from last_error

    def _sleep_before_retry(self, attempt: int) -> None:
        if self.retry_backoff > 0:
            time.sleep(self.retry_backoff * (2 ** attempt))

    @staticmethod
    def _build_messages(request: ProviderRequest) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        for item in request.messages:
            role = item.get("role", "user")
            content = item.get("content", "")
            if content:
                messages.append({"role": role, "content": content})
        return messages

    @staticmethod
    def _safe_http_error_message(exc: urllib.error.HTTPError, status_code: int) -> str:
        try:
            raw = exc.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw)
            msg = parsed.get("error", {}).get("message")
            if msg:
                return f"Groq API error ({status_code}): {msg}"
        except Exception:
            pass
        return f"Groq API returned HTTP {status_code}."

    def _parse_response(self, raw: str) -> ProviderResponse:
        try:
            data = json.loads(raw)
            choices = data.get("choices") or []
            content = choices[0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AIProviderError("Invalid response payload from Groq API.") from exc

        if not isinstance(content, str) or not content.strip():
            raise AIProviderError("Empty completion returned by Groq API.")

        raw_usage = data.get("usage")
        usage = None
        if isinstance(raw_usage, dict):
            usage = {
                k: int(v)
                for k, v in raw_usage.items()
                if isinstance(v, (int, float))
            }

        return ProviderResponse(
            content=content.strip(),
            provider_name=self.provider_name,
            model_name=str(data.get("model") or self.model),
            usage=usage,
        )
