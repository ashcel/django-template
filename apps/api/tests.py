"""Tests for the shared REST plumbing in apps.api, exercised through the
worked SocialLinkAPI (BaseREST) / SocialPlatformAPI (ReadOnlyREST) examples."""

import pytest

from apps.accounts.models import AccountSocialLink, AccountSocialPlatform


@pytest.mark.django_db
def test_missing_uid_returns_api_error_shape(auth_client):
    response = auth_client.get("/api/v1/social-links/does-not-exist/")

    assert response.status_code == 404
    assert set(response.data) == {"error", "code"}


@pytest.mark.django_db
def test_owner_field_is_stamped_on_create(auth_client, user):
    platform = AccountSocialPlatform.objects.create(name="GitHub")

    response = auth_client.post("/api/v1/social-links/", {"handle": "octocat", "platform": platform.uid})

    assert response.status_code == 201
    link = AccountSocialLink.objects.get(uid=response.data["uid"])
    assert link.actor == user


@pytest.mark.django_db
def test_readonly_rest_genuinely_rejects_writes(api_client):
    platform = AccountSocialPlatform.objects.create(name="GitHub")

    assert api_client.post("/api/v1/social-platforms/", {"name": "New"}).status_code == 405
    assert api_client.put(f"/api/v1/social-platforms/{platform.uid}/", {"name": "New"}).status_code == 405
    assert api_client.delete(f"/api/v1/social-platforms/{platform.uid}/").status_code == 405


@pytest.mark.django_db
def test_list_pagination_envelope(api_client):
    AccountSocialPlatform.objects.create(name="GitHub")

    response = api_client.get("/api/v1/social-platforms/")

    assert response.status_code == 200
    assert set(response.data) == {"count", "next", "previous", "results"}


@pytest.mark.django_db
def test_requires_auth_blocks_anonymous_callers(api_client):
    response = api_client.get("/api/v1/social-links/")

    assert response.status_code == 401
