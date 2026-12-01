"""End-to-end tests for the v1 auth flow and a worked BaseREST ownership case."""

import re

import pytest
from django.core import mail

from apps.accounts.models import AccountSocialLink, AccountSocialPlatform
from apps.api.methods import create_account
from conftest import TEST_PASSWORD


def _otp_from_latest_email():
    body = mail.outbox[-1].body
    return re.search(r"verification code is (\w+)", body).group(1)


@pytest.mark.django_db
def test_register_confirm_login_refresh_and_profile_round_trip(api_client):
    username = "newcomer@example.com"

    register = api_client.post(
        "/api/v1/auth/register/",
        {"username": username, "password": TEST_PASSWORD, "first_name": "New", "last_name": "Comer"},
    )
    assert register.status_code == 201
    assert register.data == {"success": True}
    assert len(mail.outbox) == 1

    otp = _otp_from_latest_email()
    confirm = api_client.post(
        "/api/v1/auth/confirm-signup/",
        {"username": username, "password": TEST_PASSWORD, "otp": otp},
    )
    assert confirm.status_code == 200
    assert confirm.data == {"success": True}

    login = api_client.post("/api/v1/auth/login/", {"username": username, "password": TEST_PASSWORD})
    assert login.status_code == 200
    assert set(login.data) >= {"access", "refresh", "account"}

    refresh = api_client.post("/api/v1/auth/refresh/", {"refresh": login.data["refresh"]})
    assert refresh.status_code == 200
    assert "access" in refresh.data

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.data['access']}")

    me = api_client.get("/api/v1/account/me/")
    assert me.status_code == 200
    assert me.data["username"] == username
    assert me.data["email"] == username

    patch = api_client.patch("/api/v1/account/me/", {"display_name": "Newcomer", "bio": "Hello there"})
    assert patch.status_code == 200
    assert patch.data["display_name"] == "Newcomer"
    assert patch.data["bio"] == "Hello there"


@pytest.mark.django_db
def test_login_with_bad_password_returns_403_error_shape(api_client, user):
    response = api_client.post("/api/v1/auth/login/", {"username": user.username, "password": "wrong-password"})

    assert response.status_code == 403
    assert set(response.data) == {"error", "code"}


@pytest.mark.django_db
def test_social_links_are_scoped_to_the_caller(auth_client, user):
    platform = AccountSocialPlatform.objects.create(name="GitHub")
    my_link = AccountSocialLink.objects.create(actor=user, platform=platform, handle="me")

    other = create_account(username="other@example.com", password=TEST_PASSWORD)
    other.account.setup_complete = True
    other.account.save(update_fields=["setup_complete"])
    other_link = AccountSocialLink.objects.create(actor=other, platform=platform, handle="other")

    listing = auth_client.get("/api/v1/social-links/")
    assert listing.status_code == 200
    returned_uids = {row["uid"] for row in listing.data["results"]}
    assert returned_uids == {my_link.uid}

    forbidden = auth_client.get(f"/api/v1/social-links/{other_link.uid}/")
    assert forbidden.status_code == 404
