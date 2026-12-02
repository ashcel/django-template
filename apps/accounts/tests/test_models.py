import pytest
from django.contrib.auth import authenticate, get_user_model
from django.core.cache import cache
from django.db import IntegrityError

from apps.accounts.models import User
from apps.accounts.services import touch_last_seen
from apps.accounts.tests.factories import TEST_PASSWORD, UserFactory

pytestmark = pytest.mark.django_db


def test_auth_user_model_is_the_custom_user():
    assert get_user_model() is User
    assert User.USERNAME_FIELD == "email"
    assert not hasattr(User, "username") or User.username is None


def test_create_user_normalizes_the_email_domain_and_hashes_the_password():
    user = User.objects.create_user(email="Jane@EXAMPLE.com", password=TEST_PASSWORD)

    assert user.email == "Jane@example.com"
    assert user.password != TEST_PASSWORD
    assert user.check_password(TEST_PASSWORD)
    assert user.public_id is not None
    assert not user.is_staff
    assert not user.is_email_verified


def test_create_user_without_email_is_rejected():
    with pytest.raises(ValueError, match="email"):
        User.objects.create_user(email="", password=TEST_PASSWORD)


def test_create_superuser_sets_the_flags():
    admin = User.objects.create_superuser(email="root@example.com", password=TEST_PASSWORD)

    assert admin.is_staff
    assert admin.is_superuser


def test_create_superuser_refuses_a_non_staff_flag():
    with pytest.raises(ValueError, match="is_staff"):
        User.objects.create_superuser(email="x@example.com", password=TEST_PASSWORD, is_staff=False)


def test_email_is_unique_case_insensitively():
    UserFactory(email="dup@example.com")

    with pytest.raises(IntegrityError):
        UserFactory(email="DUP@example.com")


def test_authenticate_by_email():
    user = UserFactory(email="login@example.com")

    assert authenticate(email="login@example.com", password=TEST_PASSWORD) == user
    assert authenticate(email="login@example.com", password="wrong") is None


def test_public_id_is_unique_per_user():
    assert UserFactory().public_id != UserFactory().public_id


def test_touch_last_seen_writes_at_most_once_per_interval():
    cache.clear()
    user = UserFactory()

    assert touch_last_seen(user) is True
    first = User.objects.get(pk=user.pk).last_seen_at
    assert first is not None
    assert touch_last_seen(user) is False
    assert User.objects.get(pk=user.pk).last_seen_at == first
