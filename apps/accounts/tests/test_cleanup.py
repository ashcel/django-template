from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import OneTimeCode, User

pytestmark = pytest.mark.django_db


def make_code(user: User, *, expires_in: timedelta, used_ago: timedelta | None = None) -> OneTimeCode:
    now = timezone.now()
    return OneTimeCode.objects.create(
        user=user,
        purpose=OneTimeCode.Purpose.VERIFY_EMAIL,
        code_hash="x" * 64,
        expires_at=now + expires_in,
        used_at=now - used_ago if used_ago else None,
    )


def test_deletes_only_stale_codes(user: User) -> None:
    live = make_code(user, expires_in=timedelta(minutes=10))
    just_expired = make_code(user, expires_in=timedelta(minutes=-5))  # inside the retention window
    old_expired = make_code(user, expires_in=timedelta(days=-2))
    old_used = make_code(user, expires_in=timedelta(minutes=10), used_ago=timedelta(days=2))
    recently_used = make_code(user, expires_in=timedelta(minutes=10), used_ago=timedelta(hours=1))

    out = StringIO()
    call_command("cleanup_auth_tokens", stdout=out)

    remaining = set(OneTimeCode.objects.values_list("pk", flat=True))
    assert remaining == {live.pk, just_expired.pk, recently_used.pk}
    assert old_expired.pk not in remaining and old_used.pk not in remaining
    assert "one_time_codes: 2 deleted" in out.getvalue()


def test_retention_flag_widens_the_window(user: User) -> None:
    make_code(user, expires_in=timedelta(days=-2))
    call_command("cleanup_auth_tokens", "--code-retention-hours=72", stdout=StringIO())
    assert OneTimeCode.objects.count() == 1


def test_deletes_expired_jwt_rows_and_cascades_blacklist(user: User) -> None:
    expired = RefreshToken.for_user(user)
    live = RefreshToken.for_user(user)
    expired.blacklist()
    OutstandingToken.objects.filter(jti=expired["jti"]).update(expires_at=timezone.now() - timedelta(minutes=1))

    call_command("cleanup_auth_tokens", stdout=StringIO())

    assert list(OutstandingToken.objects.values_list("jti", flat=True)) == [live["jti"]]
    assert BlacklistedToken.objects.count() == 0


def test_idempotent_on_empty_tables() -> None:
    out = StringIO()
    call_command("cleanup_auth_tokens", stdout=out)
    assert "one_time_codes: 0 deleted" in out.getvalue()
