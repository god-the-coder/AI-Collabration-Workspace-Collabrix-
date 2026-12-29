import io
import json
import urllib.error
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from api.v1.ai.exceptions import (
    AIConfigurationError,
    AIProviderError,
    AITimeoutError,
)
from api.v1.ai.integrations.groq_provider import GroqProvider
from api.v1.ai.providers.base import ProviderRequest
from api.v1.ai.providers.factory import get_ai_provider
from api.v1.ai.services.ai_service import AIService


class _FakeHTTPResponse:
    def __init__(self, payload: dict):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class AIProviderIntegrationTests(SimpleTestCase):
    @override_settings(AI_PROVIDER="groq", GROQ_API_KEY="gsk_test_123")
    def test_factory_selects_groq_provider(self):
        provider = get_ai_provider()
        self.assertIsInstance(provider, GroqProvider)
        self.assertEqual(provider.provider_name, "groq")

    @override_settings(AI_PROVIDER="unknown-provider")
    def test_factory_rejects_unknown_provider(self):
        with self.assertRaises(AIConfigurationError):
            get_ai_provider()

    def test_groq_provider_rejects_missing_or_placeholder_key(self):
        with self.assertRaises(AIConfigurationError):
            GroqProvider(api_key="")
        with self.assertRaises(AIConfigurationError):
            GroqProvider(api_key="your_groq_key")

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    def test_groq_provider_generates_response(self, mock_urlopen):
        mock_urlopen.return_value = _FakeHTTPResponse(
            {
                "model": "llama-3.3-70b-versatile",
                "choices": [
                    {"message": {"role": "assistant", "content": "Hello from Groq!"}}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
            }
        )
        provider = GroqProvider(api_key="gsk_test_123", max_retries=0)
        res = provider.generate(
            ProviderRequest(
                system_prompt="Be concise.",
                messages=[{"role": "user", "content": "Say hi"}],
            )
        )
        self.assertEqual(res.content, "Hello from Groq!")
        self.assertEqual(res.provider_name, "groq")
        self.assertEqual(res.usage["total_tokens"], 14)

    @patch("api.v1.ai.integrations.groq_provider.time.sleep")
    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    def test_groq_provider_retries_on_503_then_succeeds(self, mock_urlopen, mock_sleep):
        http_503 = urllib.error.HTTPError(
            url="https://api.groq.com/openai/v1/chat/completions",
            code=503,
            msg="Service Unavailable",
            hdrs=None,
            fp=io.BytesIO(b'{"error":{"message":"Temporarily overloaded"}}'),
        )
        mock_urlopen.side_effect = [
            http_503,
            _FakeHTTPResponse(
                {"choices": [{"message": {"content": "Recovered!"}}]}
            ),
        ]
        provider = GroqProvider(api_key="gsk_test_123", max_retries=2, retry_backoff=0.1)
        res = provider.generate(
            ProviderRequest(system_prompt="", messages=[{"role": "user", "content": "Ping"}])
        )
        self.assertEqual(res.content, "Recovered!")
        self.assertEqual(mock_urlopen.call_count, 2)
        mock_sleep.assert_called_once()

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    def test_groq_provider_does_not_retry_on_401(self, mock_urlopen):
        http_401 = urllib.error.HTTPError(
            url="https://api.groq.com/openai/v1/chat/completions",
            code=401,
            msg="Unauthorized",
            hdrs=None,
            fp=io.BytesIO(b'{"error":{"message":"Invalid API key"}}'),
        )
        mock_urlopen.side_effect = http_401
        provider = GroqProvider(api_key="gsk_bad", max_retries=2, retry_backoff=0)
        with self.assertRaises(AIProviderError) as ctx:
            provider.generate(
                ProviderRequest(system_prompt="", messages=[{"role": "user", "content": "Hi"}])
            )
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(mock_urlopen.call_count, 1)

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    def test_groq_provider_timeout_raises_ai_timeout_error(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("timed out")
        provider = GroqProvider(api_key="gsk_test_123", max_retries=1, retry_backoff=0)
        with self.assertRaises(AITimeoutError):
            provider.generate(
                ProviderRequest(system_prompt="", messages=[{"role": "user", "content": "Hi"}])
            )
        self.assertEqual(mock_urlopen.call_count, 2)

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    @override_settings(AI_PROVIDER="groq", GROQ_API_KEY="gsk_test_123")
    def test_ai_service_run_returns_generated_text(self, mock_urlopen):
        mock_urlopen.return_value = _FakeHTTPResponse(
            {"choices": [{"message": {"content": "Collabrix AI ready."}}]}
        )
        service = AIService()
        reply = service.run("Status check")
        self.assertEqual(reply, "Collabrix AI ready.")
