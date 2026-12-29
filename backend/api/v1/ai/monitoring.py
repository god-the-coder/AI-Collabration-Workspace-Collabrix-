"""AI observability: structured latency, failure, token, and cost tracking."""

import logging
import threading
import time
from contextlib import contextmanager
from typing import Any

logger = logging.getLogger("collabrix.ai")

# Conservative default per-1M token rates (USD) for rough cost estimation.
_DEFAULT_INPUT_COST_PER_1M = 0.15
_DEFAULT_OUTPUT_COST_PER_1M = 0.60


class AIMetricsRegistry:
    """Thread-safe in-memory metrics collector for AI requests."""

    def __init__(self):
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._total_requests = 0
            self._failed_requests = 0
            self._timeout_requests = 0
            self._total_latency_ms = 0.0
            self._prompt_tokens = 0
            self._completion_tokens = 0
            self._estimated_cost_usd = 0.0

    def record(
        self,
        *,
        provider_name: str,
        model_name: str,
        latency_ms: float,
        status: str,
        usage: dict[str, int] | None = None,
        error: str | None = None,
    ) -> None:
        prompt_toks = int((usage or {}).get("prompt_tokens", 0))
        completion_toks = int((usage or {}).get("completion_tokens", 0))
        cost_usd = (
            (prompt_toks / 1_000_000.0) * _DEFAULT_INPUT_COST_PER_1M
            + (completion_toks / 1_000_000.0) * _DEFAULT_OUTPUT_COST_PER_1M
        )

        with self._lock:
            self._total_requests += 1
            self._total_latency_ms += max(0.0, float(latency_ms))
            self._prompt_tokens += prompt_toks
            self._completion_tokens += completion_toks
            self._estimated_cost_usd += cost_usd
            if status == "timeout":
                self._timeout_requests += 1
                self._failed_requests += 1
            elif status != "success":
                self._failed_requests += 1

        if status == "success":
            logger.info(
                "ai_call_success provider=%s model=%s latency_ms=%.2f prompt_tokens=%d completion_tokens=%d",
                provider_name,
                model_name,
                latency_ms,
                prompt_toks,
                completion_toks,
            )
        else:
            logger.warning(
                "ai_call_failure provider=%s model=%s status=%s latency_ms=%.2f error=%s",
                provider_name,
                model_name,
                status,
                latency_ms,
                error or "unknown",
            )

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg_latency = (
                round(self._total_latency_ms / self._total_requests, 2)
                if self._total_requests
                else 0.0
            )
            return {
                "total_requests": self._total_requests,
                "failed_requests": self._failed_requests,
                "timeout_requests": self._timeout_requests,
                "avg_latency_ms": avg_latency,
                "prompt_tokens": self._prompt_tokens,
                "completion_tokens": self._completion_tokens,
                "total_tokens": self._prompt_tokens + self._completion_tokens,
                "estimated_cost_usd": round(self._estimated_cost_usd, 6),
            }


ai_metrics = AIMetricsRegistry()


@contextmanager
def track_ai_latency():
    start = time.perf_counter()
    yield lambda: (time.perf_counter() - start) * 1000.0
