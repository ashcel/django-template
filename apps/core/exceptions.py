"""Domain exceptions and the DRF exception handler that renders the error envelope.

Every error response has one shape::

    {"error": {"code": "validation_error", "message": "...", "fields": {"email": ["..."]}, "request_id": "..."}}

``fields`` is only present for validation errors. Services raise the classes below; DRF's own
exceptions, ``Http404`` and Django's ``PermissionDenied`` are mapped onto the same shape.
Unhandled errors are left to Django (500, no internals leaked, Sentry captures them).
"""

from typing import Any

import structlog
from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework import exceptions as drf_exceptions
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

log = structlog.get_logger(__name__)


class DomainError(Exception):
    """Base class for errors raised by services. Subclasses set the HTTP status and default code."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    default_code = "error"
    default_message = "The request could not be processed."

    def __init__(self, message: str | None = None, *, code: str | None = None) -> None:
        self.message = message or self.default_message
        self.code = code or self.default_code
        super().__init__(self.message)


class NotFound(DomainError):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "not_found"
    default_message = "Resource could not be found."


class Forbidden(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "forbidden"
    default_message = "You do not have permission to perform this action."


class Conflict(DomainError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"
    default_message = "This resource already exists."


class BusinessRuleError(DomainError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_code = "business_rule_violation"
    default_message = "The request violates a business rule."


def error_body(code: str, message: str, *, fields: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build the envelope. ``request_id`` comes from django-structlog's bound context."""
    body: dict[str, Any] = {
        "code": code,
        "message": message,
        "request_id": structlog.contextvars.get_contextvars().get("request_id"),
    }
    if fields:
        body["fields"] = fields
    return {"error": body}


def _flatten(detail: Any) -> Any:
    """Turn DRF ``ErrorDetail`` trees into plain strings, keeping the dict/list nesting."""
    if isinstance(detail, dict):
        return {key: _flatten(value) for key, value in detail.items()}
    if isinstance(detail, list):
        return [_flatten(item) for item in detail]
    return str(detail)


def handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """``REST_FRAMEWORK["EXCEPTION_HANDLER"]``."""
    if isinstance(exc, DomainError):
        log.info("api_error", code=exc.code, status=exc.status_code)
        return Response(error_body(exc.code, exc.message), status=exc.status_code)

    if isinstance(exc, Http404):
        exc = drf_exceptions.NotFound()
    elif isinstance(exc, PermissionDenied):
        exc = drf_exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # unhandled: Django answers 500 and Sentry captures it.

    if isinstance(exc, drf_exceptions.ValidationError):
        detail = _flatten(exc.detail)
        fields = detail if isinstance(detail, dict) else {"non_field_errors": detail}
        body = error_body("validation_error", "Invalid input.", fields=fields)
    elif isinstance(exc, drf_exceptions.APIException):
        codes: Any = exc.get_codes()
        detail = exc.detail
        if isinstance(detail, dict):  # e.g. simplejwt's InvalidToken: {"detail": ..., "code": ..., "messages": [...]}
            body = error_body(str(codes.get("detail", "error")), str(detail.get("detail", exc.default_detail)))
        else:
            body = error_body(str(codes), str(detail))
    else:  # pragma: no cover - drf_exception_handler only returns for the types above
        body = error_body("error", "The request could not be processed.")

    if response.status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
        log.error("api_error", code=body["error"]["code"], status=response.status_code)
    else:
        log.info("api_error", code=body["error"]["code"], status=response.status_code)

    response.data = body
    return response
