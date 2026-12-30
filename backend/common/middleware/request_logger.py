import logging
import time

logger = logging.getLogger("collabrix.requests")
SLOW_REQUEST_MS = 500.0


class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.perf_counter()
        response = self.get_response(request)
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        log_fn = logger.warning if duration_ms >= SLOW_REQUEST_MS else logger.info
        log_fn(
            "api_request method=%s path=%s status=%s duration_ms=%.2f",
            request.method,
            request.path,
            getattr(response, "status_code", 0),
            duration_ms,
        )

        return response
