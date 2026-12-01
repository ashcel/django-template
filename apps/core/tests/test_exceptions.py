"""Handler behaviour, exercised through a throwaway view with the real DRF stack."""

import pytest
from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework import serializers
from rest_framework.exceptions import MethodNotAllowed, NotAuthenticated, Throttled
from rest_framework.permissions import AllowAny
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from apps.core import exceptions as exc


def _call(error: Exception):
    class Boom(APIView):
        permission_classes = [AllowAny]

        def get(self, request):
            raise error

    return Boom.as_view()(APIRequestFactory().get("/boom/"))


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (exc.NotFound(), 404, "not_found"),
        (exc.Forbidden(), 403, "forbidden"),
        (exc.Conflict("Taken."), 409, "conflict"),
        (exc.BusinessRuleError("Cannot do that.", code="over_limit"), 422, "over_limit"),
        (Http404(), 404, "not_found"),
        (PermissionDenied(), 403, "permission_denied"),
        (NotAuthenticated(), 401, "not_authenticated"),
        (MethodNotAllowed("GET"), 405, "method_not_allowed"),
        (Throttled(), 429, "throttled"),
    ],
)
def test_maps_errors_onto_the_envelope(error, status, code):
    response = _call(error)

    assert response.status_code == status
    assert set(response.data) == {"error"}
    assert response.data["error"]["code"] == code
    assert response.data["error"]["message"]
    assert "request_id" in response.data["error"]
    assert "fields" not in response.data["error"]


def test_validation_errors_carry_field_messages():
    response = _call(serializers.ValidationError({"email": ["Enter a valid email address."], "age": "Too low."}))

    assert response.status_code == 400
    error = response.data["error"]
    assert error["code"] == "validation_error"
    assert error["fields"] == {"email": ["Enter a valid email address."], "age": "Too low."}


def test_non_field_validation_errors_are_grouped():
    response = _call(serializers.ValidationError(["Bad."]))

    assert response.data["error"]["fields"] == {"non_field_errors": ["Bad."]}


def test_unhandled_errors_are_not_swallowed():
    with pytest.raises(RuntimeError):
        _call(RuntimeError("boom"))


def test_request_id_is_taken_from_the_structlog_context():
    import structlog

    structlog.contextvars.bind_contextvars(request_id="req-123")
    try:
        assert _call(exc.NotFound()).data["error"]["request_id"] == "req-123"
    finally:
        structlog.contextvars.clear_contextvars()
