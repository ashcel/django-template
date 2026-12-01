"""Model-level tests for apps.accounts — the pattern to copy for other apps."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.utils.timezone import now

from apps.accounts.methods import mark_as_used
from apps.accounts.models import Account, AccountCreationOTP, AccountRole
from apps.api.methods import create_account


@pytest.mark.django_db
class TestOTPToken:
    def test_fresh_otp_is_valid(self):
        actor = User.objects.create_user(username="otp1@example.com", password="whatever")
        otp = AccountCreationOTP.objects.create(actor=actor, otp="abc123", expires_on=now() + timedelta(minutes=15))

        assert otp.is_valid() is True

    def test_expired_otp_is_invalid(self):
        actor = User.objects.create_user(username="otp2@example.com", password="whatever")
        otp = AccountCreationOTP.objects.create(actor=actor, otp="abc123", expires_on=now() - timedelta(minutes=1))

        assert otp.is_valid() is False

    def test_mark_as_used_burns_the_otp(self):
        actor = User.objects.create_user(username="otp3@example.com", password="whatever")
        otp = AccountCreationOTP.objects.create(actor=actor, otp="abc123", expires_on=now() + timedelta(minutes=15))

        mark_as_used(otp)
        otp.refresh_from_db()

        assert otp.used_on is not None
        assert otp.is_valid() is False


@pytest.mark.django_db
class TestAccountCreation:
    """apps.accounts wires no post_save signal — Account rows only ever come
    from apps.api.methods.create_account. Assert that reality rather than the
    signal you might expect from other Django projects."""

    def test_plain_user_creation_does_not_create_an_account(self):
        actor = User.objects.create_user(username="bare@example.com", password="whatever")

        assert Account.objects.filter(actor=actor).exists() is False

    def test_create_account_helper_creates_the_account(self):
        actor = create_account(username="paired@example.com", password="whatever")

        assert Account.objects.filter(actor=actor).exists() is True
        assert actor.account.setup_complete is False


@pytest.mark.django_db
def test_uid_is_generated_and_unique():
    """uid has no unique= constraint at the DB level — this only confirms the
    uuid4 default actually produces distinct values, not that the DB enforces it."""
    role_a = AccountRole.objects.create(label="role-a")
    role_b = AccountRole.objects.create(label="role-b")

    assert role_a.uid
    assert role_a.uid != role_b.uid
