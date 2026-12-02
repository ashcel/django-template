import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.mark.urls("apps.api.tests.urls")
def test_bearer_auth_authenticates_and_records_last_seen(auth_client, user):
    cache.clear()

    assert auth_client.get("/mine/").status_code == 200
    assert User.objects.get(pk=user.pk).last_seen_at is not None


@override_settings(DEBUG=True)
def test_bad_token_is_rejected_with_the_envelope(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer nope")
    response = api_client.get("/api/schema/")

    assert response.status_code == 401
    assert response.data["error"]["code"] == "token_not_valid"


@override_settings(DEBUG=True)
def test_schema_and_docs_are_open_when_debug_is_on(api_client):
    assert api_client.get("/api/schema/").status_code == 200
    assert api_client.get("/api/docs/").status_code == 200


@override_settings(DEBUG=False)
def test_schema_is_staff_only_when_debug_is_off(api_client):
    assert api_client.get("/api/schema/").status_code == 401

    member = APIClient()
    member.force_authenticate(UserFactory())
    assert member.get("/api/schema/").status_code == 403

    staff = APIClient()
    staff.force_authenticate(UserFactory(is_staff=True))
    assert staff.get("/api/schema/").status_code == 200


def test_example_endpoints_produce_a_warning_free_schema_with_the_error_envelope(tmp_path):
    out = tmp_path / "schema.yml"

    call_command("spectacular", "--urlconf", "apps.api.tests.urls", "--validate", "--fail-on-warn", "--file", str(out))

    text = out.read_text()
    assert "ErrorEnvelope" in text
    assert "/mine/{public_id}/" in text
