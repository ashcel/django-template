import logging
import time

log = logging.getLogger(__name__)


class RequestLogMiddleware:
    """Logs one line per request: method, path, status and duration."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.monotonic()
        response = self.get_response(request)
        duration_ms = (time.monotonic() - started) * 1000

        log.info(
            "request method=%s path=%s status=%s duration_ms=%.1f user=%s",
            request.method,
            request.path,
            response.status_code,
            duration_ms,
            getattr(request.user, "pk", None) if hasattr(request, "user") else None,
        )

        return response
