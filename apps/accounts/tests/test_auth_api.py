import re
from datetime import timedelta

import pytest
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from apps.accounts.models import OneTimeCode, User
from apps.accounts.tests.factories import TEST_PASSWORD, UserFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/auth"
NEW_PASSWORD = "Orange!Harbor77Lamp"


def last_code() -> str:
    match = re.search(r"\b(\d{6})\b", str(mail.outbox[-1].body))
    assert match
    return match.group(1)


def post(client, path, **data):
    """POST and run the on_commit hooks (the email tasks) that the request queued."""
    with TestCase.captureOnCommitCallbacks(execute=True):
        return client.post(f"{BASE}/{path}/", data, format="json")


def register(client, email="new@example.com", password=TEST_PASSWORD):
    return post(client, "register", email=email, password=password)


# --- register / verify ------------------------------------------------------------------------------------


def test_register_verify_login_me_happy_path(api_client):
    assert register(api_client).status_code == 202
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["new@example.com"]

    # unverified accounts cannot log in yet, and the answer is the generic one
    blocked = post(api_client, "login", email="new@example.com", password=TEST_PASSWORD)
    assert blocked.status_code == 401
    assert blocked.data["error"]["code"] == "invalid_credentials"

    assert post(api_client, "verify-email", email="new@example.com", code=last_code()).status_code == 200
    tokens = post(api_client, "login", email="new@example.com", password=TEST_PASSWORD)
    assert tokens.status_code == 200

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens.data['access']}")
    me = api_client.get("/api/v1/me/")
    assert me.status_code == 200
    assert me.data["email"] == "new@example.com"
    assert me.data["email_verified_at"] is not None
    assert "password" not in me.data


def test_register_normalizes_email_case(api_client):
    register(api_client, email="  Mixed@Example.COM ")
    assert User.objects.get().email == "mixed@example.com"


def test_register_rejects_weak_password_with_field_errors(api_client):
    response = register(api_client, password="12345678")
    assert response.status_code == 400
    assert response.data["error"]["code"] == "validation_error"
    assert response.data["error"]["fields"]["non_field_errors"]
    assert User.objects.count() == 0


def test_register_is_enumeration_safe(api_client):
    UserFactory(email="taken@example.com")
    unverified = UserFactory(email="pending@example.com", email_verified_at=None)

    fresh = register(api_client, email="fresh@example.com")
    verified = register(api_client, email="taken@example.com")
    pending = register(api_client, email="pending@example.com")

    assert fresh.status_code == verified.status_code == pending.status_code == 202
    assert fresh.data == verified.data == pending.data
    # an existing account keeps its password and gets no new user row
    assert User.objects.filter(email="taken@example.com").count() == 1
    assert User.objects.get(pk=unverified.pk).check_password(TEST_PASSWORD)
    # the verified account got no mail; the unverified one got a fresh code
    recipients = sorted(m.to[0] for m in mail.outbox)
    assert recipients == ["fresh@example.com", "pending@example.com"]


def test_register_does_not_overwrite_an_existing_password(api_client):
    existing = UserFactory(email="taken@example.com")
    register(api_client, email="taken@example.com", password=NEW_PASSWORD)
    assert User.objects.get(pk=existing.pk).check_password(TEST_PASSWORD)


def test_wrong_code_five_times_locks_the_code(api_client):
    register(api_client)
    good = last_code()
    wrong = "000000" if good != "000000" else "111111"

    for _ in range(5):
        response = post(api_client, "verify-email", email="new@example.com", code=wrong)
        assert response.status_code == 400
        assert response.data["error"]["code"] == "invalid_code"

    locked = post(api_client, "verify-email", email="new@example.com", code=good)
    assert locked.status_code == 400
    assert locked.data["error"]["code"] == "invalid_code"
    assert not User.objects.get().is_email_verified
    assert OneTimeCode.objects.get().attempts == 5


def test_four_wrong_codes_then_the_right_one_still_works(api_client):
    register(api_client)
    good = last_code()
    wrong = "000000" if good != "000000" else "111111"
    for _ in range(4):
        post(api_client, "verify-email", email="new@example.com", code=wrong)
    assert post(api_client, "verify-email", email="new@example.com", code=good).status_code == 200


def test_expired_code_is_rejected(api_client):
    register(api_client)
    OneTimeCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))

    response = post(api_client, "verify-email", email="new@example.com", code=last_code())

    assert response.status_code == 400
    assert response.data["error"]["code"] == "invalid_code"
    assert not User.objects.get().is_email_verified


def test_code_is_single_use(api_client):
    register(api_client)
    code = last_code()
    assert post(api_client, "verify-email", email="new@example.com", code=code).status_code == 200
    assert post(api_client, "verify-email", email="new@example.com", code=code).status_code == 400


def test_stored_code_is_hashed():
    user = UserFactory(email_verified_at=None)
    from apps.accounts.services import issue_code

    code = issue_code(user, OneTimeCode.Purpose.VERIFY_EMAIL)

    stored = OneTimeCode.objects.get()
    assert code is not None and code not in stored.code_hash
    assert len(stored.code_hash) == 64


@override_settings(OTP_RESEND_COOLDOWN_SECONDS=60)
def test_resend_issues_a_new_code_and_invalidates_the_old_one(api_client):
    register(api_client)
    old = last_code()
    OneTimeCode.objects.update(created_at=timezone.now() - timedelta(minutes=2))

    assert post(api_client, "resend-otp", email="new@example.com").status_code == 202
    new = last_code()

    assert len(mail.outbox) == 2
    if old != new:
        assert post(api_client, "verify-email", email="new@example.com", code=old).status_code == 400
    assert post(api_client, "verify-email", email="new@example.com", code=new).status_code == 200


@override_settings(OTP_RESEND_COOLDOWN_SECONDS=60)
def test_resend_inside_the_cooldown_sends_nothing_but_answers_the_same(api_client):
    register(api_client)
    response = post(api_client, "resend-otp", email="new@example.com")
    assert response.status_code == 202
    assert len(mail.outbox) == 1


def test_resend_is_enumeration_safe(api_client):
    UserFactory(email="pending@example.com", email_verified_at=None)
    UserFactory(email="done@example.com")

    answers = [
        post(api_client, "resend-otp", email=e)
        for e in ("pending@example.com", "done@example.com", "ghost@example.com")
    ]

    assert {r.status_code for r in answers} == {202}
    assert answers[0].data == answers[1].data == answers[2].data
    assert [m.to[0] for m in mail.outbox] == ["pending@example.com"]


def test_verify_unknown_email_matches_wrong_code_response(api_client):
    UserFactory(email="pending@example.com", email_verified_at=None)
    known = post(api_client, "verify-email", email="pending@example.com", code="123456")
    unknown = post(api_client, "verify-email", email="ghost@example.com", code="123456")

    assert known.status_code == unknown.status_code == 400
    assert known.data["error"]["code"] == unknown.data["error"]["code"] == "invalid_code"
    assert known.data["error"]["message"] == unknown.data["error"]["message"]


def test_verify_requires_a_six_digit_string(api_client):
    response = post(api_client, "verify-email", email="a@example.com", code="12")
    assert response.status_code == 400
    assert response.data["error"]["code"] == "validation_error"


# --- login --------------------------------------------------------------------------------------------------


def test_login_failures_share_one_answer(api_client):
    UserFactory(email="jane@example.com")
    UserFactory(email="pending@example.com", email_verified_at=None)
    UserFactory(email="off@example.com", is_active=False)

    cases = [
        ("jane@example.com", "wrong-password"),
        ("ghost@example.com", TEST_PASSWORD),
        ("pending@example.com", TEST_PASSWORD),
        ("off@example.com", TEST_PASSWORD),
    ]
    bodies = []
    for email, password in cases:
        response = post(api_client, "login", email=email, password=password)
        assert response.status_code == 401
        body = response.data["error"]
        bodies.append((body["code"], body["message"]))
    assert len(set(bodies)) == 1


def test_login_is_case_insensitive_and_updates_last_login(api_client):
    user = UserFactory(email="jane@example.com")
    response = post(api_client, "login", email="JANE@example.com", password=TEST_PASSWORD)
    assert response.status_code == 200
    assert User.objects.get(pk=user.pk).last_login is not None


@override_settings(ALLOW_UNVERIFIED_LOGIN=True)
def test_unverified_login_can_be_allowed(api_client):
    UserFactory(email="pending@example.com", email_verified_at=None)
    assert post(api_client, "login", email="pending@example.com", password=TEST_PASSWORD).status_code == 200


def test_login_is_throttled_with_429(api_client, monkeypatch):
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, "auth_login", "2/min")
    UserFactory(email="jane@example.com")

    statuses = [post(api_client, "login", email="jane@example.com", password="nope").status_code for _ in range(3)]

    assert statuses == [401, 401, 429]
    assert post(api_client, "login", email="jane@example.com", password="nope").data["error"]["code"] == "throttled"


@pytest.mark.parametrize(
    ("scope", "path", "payload"),
    [
        ("auth_otp", "register", {"email": "a@example.com", "password": TEST_PASSWORD}),
        ("auth_otp", "verify-email", {"email": "a@example.com", "code": "123456"}),
        ("auth_otp", "resend-otp", {"email": "a@example.com"}),
        ("auth_reset", "password-reset", {"email": "a@example.com"}),
        (
            "auth_reset",
            "password-reset/confirm",
            {"email": "a@example.com", "code": "123456", "new_password": NEW_PASSWORD},
        ),
    ],
)
def test_every_code_endpoint_is_throttled(api_client, monkeypatch, scope, path, payload):
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, scope, "1/min")
    post(api_client, path, **payload)
    assert post(api_client, path, **payload).status_code == 429


# --- refresh / logout -----------------------------------------------------------------------------------------


def login_tokens(client):
    UserFactory(email="jane@example.com")
    return post(client, "login", email="jane@example.com", password=TEST_PASSWORD).data


def test_refresh_rotates_and_the_old_refresh_is_blacklisted(api_client):
    tokens = login_tokens(api_client)

    rotated = post(api_client, "refresh", refresh=tokens["refresh"])
    assert rotated.status_code == 200
    assert rotated.data["refresh"] != tokens["refresh"]

    replay = post(api_client, "refresh", refresh=tokens["refresh"])
    assert replay.status_code == 401
    assert replay.data["error"]["code"] == "token_not_valid"


def test_logout_blacklists_the_refresh_token(api_client):
    tokens = login_tokens(api_client)

    assert post(api_client, "logout", refresh=tokens["refresh"]).status_code == 204
    assert BlacklistedToken.objects.count() == 1

    after = post(api_client, "refresh", refresh=tokens["refresh"])
    assert after.status_code == 401
    assert after.data["error"]["code"] == "token_not_valid"
    assert post(api_client, "logout", refresh=tokens["refresh"]).status_code == 400


def test_logout_rejects_garbage(api_client):
    response = post(api_client, "logout", refresh="not-a-token")
    assert response.status_code == 400
    assert response.data["error"]["code"] == "validation_error"


def test_expired_access_header_does_not_break_public_endpoints(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer garbage")
    assert register(api_client).status_code == 202


# --- password reset ---------------------------------------------------------------------------------------------


def test_password_reset_flow_changes_password_and_revokes_sessions(api_client):
    UserFactory(email="jane@example.com")
    tokens = post(api_client, "login", email="jane@example.com", password=TEST_PASSWORD).data

    assert post(api_client, "password-reset", email="jane@example.com").status_code == 202
    done = post(
        api_client, "password-reset/confirm", email="jane@example.com", code=last_code(), new_password=NEW_PASSWORD
    )

    assert done.status_code == 200
    assert post(api_client, "login", email="jane@example.com", password=TEST_PASSWORD).status_code == 401
    assert post(api_client, "login", email="jane@example.com", password=NEW_PASSWORD).status_code == 200
    # sessions that existed before the reset are dead
    assert post(api_client, "refresh", refresh=tokens["refresh"]).status_code == 401


def test_password_reset_request_is_enumeration_safe(api_client):
    UserFactory(email="jane@example.com")
    known = post(api_client, "password-reset", email="jane@example.com")
    unknown = post(api_client, "password-reset", email="ghost@example.com")

    assert known.status_code == unknown.status_code == 202
    assert known.data == unknown.data
    assert [m.to[0] for m in mail.outbox] == ["jane@example.com"]


def test_password_reset_wrong_code_locks_after_five_and_keeps_old_password(api_client):
    UserFactory(email="jane@example.com")
    post(api_client, "password-reset", email="jane@example.com")
    good = last_code()
    wrong = "000000" if good != "000000" else "111111"

    for _ in range(5):
        r = post(api_client, "password-reset/confirm", email="jane@example.com", code=wrong, new_password=NEW_PASSWORD)
        assert r.status_code == 400

    r = post(api_client, "password-reset/confirm", email="jane@example.com", code=good, new_password=NEW_PASSWORD)
    assert r.status_code == 400
    assert post(api_client, "login", email="jane@example.com", password=TEST_PASSWORD).status_code == 200


def test_password_reset_confirm_unknown_email_looks_like_a_wrong_code(api_client):
    r = post(api_client, "password-reset/confirm", email="ghost@example.com", code="123456", new_password=NEW_PASSWORD)
    assert r.status_code == 400
    assert r.data["error"]["code"] == "invalid_code"


def test_password_reset_weak_password_does_not_burn_the_code(api_client):
    UserFactory(email="jane@example.com")
    post(api_client, "password-reset", email="jane@example.com")
    code = last_code()

    weak = post(api_client, "password-reset/confirm", email="jane@example.com", code=code, new_password="123")
    assert weak.status_code == 400
    assert weak.data["error"]["code"] == "validation_error"
    assert OneTimeCode.objects.get().attempts == 0

    ok = post(api_client, "password-reset/confirm", email="jane@example.com", code=code, new_password=NEW_PASSWORD)
    assert ok.status_code == 200


def test_reset_code_cannot_verify_an_email(api_client):
    UserFactory(email="jane@example.com", email_verified_at=None)
    post(api_client, "password-reset", email="jane@example.com")
    assert post(api_client, "verify-email", email="jane@example.com", code=last_code()).status_code == 400


def test_password_reset_marks_an_unverified_email_verified(api_client):
    user = UserFactory(email="jane@example.com", email_verified_at=None)
    post(api_client, "password-reset", email="jane@example.com")
    post(api_client, "password-reset/confirm", email="jane@example.com", code=last_code(), new_password=NEW_PASSWORD)
    assert User.objects.get(pk=user.pk).is_email_verified


# --- me ---------------------------------------------------------------------------------------------------------


def test_me_requires_authentication(api_client):
    assert api_client.get("/api/v1/me/").status_code == 401


def test_me_patch_only_changes_display_name(auth_client, user):
    response = auth_client.patch("/api/v1/me/", {"display_name": "Janet", "email": "x@example.com"}, format="json")

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.display_name == "Janet"
    assert user.email == "jane@example.com"


def test_me_has_no_put_or_delete(auth_client):
    assert auth_client.put("/api/v1/me/", {}, format="json").status_code == 405
    assert auth_client.delete("/api/v1/me/").status_code == 405


def test_anonymous_client_sees_nothing_of_other_users(api_client):
    assert isinstance(api_client, APIClient)
    assert api_client.get("/api/v1/me/").status_code == 401


def test_register_survives_losing_a_race_to_a_concurrent_registration(api_client, monkeypatch):
    from django.db import IntegrityError

    winner = UserFactory(email="race@example.com", email_verified_at=None)
    monkeypatch.setattr(User.objects, "create_user", lambda **kw: (_ for _ in ()).throw(IntegrityError()))
    monkeypatch.setattr("apps.accounts.services.get_user_by_email", _first_miss(winner))

    assert register(api_client, email="race@example.com").status_code == 202
    assert [m.to[0] for m in mail.outbox] == ["race@example.com"]


def _first_miss(winner):
    calls = {"n": 0}

    def lookup(email):
        calls["n"] += 1
        return None if calls["n"] == 1 else winner

    return lookup
