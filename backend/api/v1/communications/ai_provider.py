import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from rest_framework.exceptions import APIException


class AIProviderError(APIException):
    status_code = 502
    default_detail = "The AI provider could not complete this request."
    default_code = "ai_provider_error"


class AIProviderUnavailable(APIException):
    status_code = 503
    default_detail = "The AI assistant is not configured."
    default_code = "ai_provider_unavailable"


class AIProvider:
    @staticmethod
    def is_configured():
        return bool(settings.OPENAI_API_KEY.strip())

    @classmethod
    def complete(cls, messages, max_tokens=700):
        if not cls.is_configured():
            raise AIProviderUnavailable(
                "The AI assistant is not configured. Set OPENAI_API_KEY."
            )

        payload = json.dumps(
            {
                "model": settings.OPENAI_MODEL,
                "messages": messages,
                "max_tokens": max_tokens,
            }
        ).encode("utf-8")
        request = Request(
            f"{settings.OPENAI_BASE_URL.rstrip('/')}/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=settings.AI_REQUEST_TIMEOUT) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise AIProviderError() from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise AIProviderError() from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AIProviderError() from exc

        try:
            content = result["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError() from exc
        if not isinstance(content, str) or not content.strip():
            raise AIProviderError()
        return content.strip()
