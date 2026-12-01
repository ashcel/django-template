"""Write-side functions for accounts."""

import hashlib
import hmac
import secrets
from datetime import timedelta
from functools import partial

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import update_last_login
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.accounts.exceptions import InvalidCode, InvalidCredentials
from apps.accounts.models import OneTimeCode, User
from apps.accounts.tasks import send_code_email

LAST_SEEN_INTERVAL = timedelta(minutes=5)


def touch_last_seen(user: User) -> bool:
    """Record activity, at most once per ``LAST_SEEN_INTERVAL`` per user. True when a write happened.

    The cache key is the guard, so a busy client costs one cache hit per request instead of one UPDATE.
    The queryset update skips ``save()`` signals and never loads related rows.
    """
    if not cache.add(f"accounts:last_seen:{user.pk}", 1, int(LAST_SEEN_INTERVAL.total_seconds())):
        return False
    now = timezone.now()
    User.objects.filter(pk=user.pk).update(last_seen_at=now)
    user.last_seen_at = now
    return True


# --- one-time codes -------------------------------------------------------------------------------------------


def _hash_code(purpose: str, user_id: int, code: str) -> str:
    message = f"{purpose}|{user_id}|{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def get_user_by_email(email: str) -> User | None:
    return User.objects.filter(email__iexact=email).first()


def issue_code(user: User, purpose: OneTimeCode.Purpose) -> str | None:
    """Create a fresh 6-digit code and invalidate earlier ones. None while the resend cooldown is running."""
    now = timezone.now()
    cooldown = timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS)
    with transaction.atomic():
        live = OneTimeCode.objects.filter(user=user, purpose=purpose, used_at__isnull=True)
        newest = live.order_by("-created_at").first()
        if newest is not None and now - newest.created_at < cooldown:
            return None
        live.update(used_at=now)
        code = f"{secrets.randbelow(10**6):06d}"
        OneTimeCode.objects.create(
            user=user,
            purpose=purpose,
            code_hash=_hash_code(purpose, user.pk, code),
            expires_at=now + timedelta(minutes=settings.OTP_EXPIRY_MINUTES),
        )
    return code


def send_code(user: User, purpose: OneTimeCode.Purpose) -> None:
    """Issue a code and mail it once the surrounding transaction commits."""
    code = issue_code(user, purpose)
    if code is not None:
        transaction.on_commit(partial(send_code_email.enqueue, user_id=user.pk, purpose=str(purpose), code=code))


def consume_code(user: User | None, purpose: OneTimeCode.Purpose, code: str) -> bool:
    """True when ``code`` matches the newest live code, which is then spent.

    A miss bumps ``attempts``; at ``OTP_MAX_ATTEMPTS`` the code is locked and even the right value fails.
    Returns False instead of raising so the counter update is committed.
    """
    if user is None:
        _hash_code(purpose, 0, code)  # keep the work comparable to the real path
        return False
    now = timezone.now()
    with transaction.atomic():
        otp = (
            OneTimeCode.objects.select_for_update()
            .filter(user=user, purpose=purpose, used_at__isnull=True)
            .order_by("-created_at")
            .first()
        )
        if otp is None or otp.expires_at <= now or otp.attempts >= settings.OTP_MAX_ATTEMPTS:
            return False
        if hmac.compare_digest(otp.code_hash, _hash_code(purpose, user.pk, code)):
            otp.used_at = now
            otp.save(update_fields=["used_at", "updated_at"])
            return True
        OneTimeCode.objects.filter(pk=otp.pk).update(attempts=F("attempts") + 1)
        return False


# --- flows ----------------------------------------------------------------------------------------------------


def register(*, email: str, password: str, display_name: str = "") -> None:
    """Create an unverified user and mail a code. Silent when the address is taken (enumeration-safe)."""
    user = get_user_by_email(email)
    if user is None:
        try:
            with transaction.atomic():
                user = User.objects.create_user(email=email, password=password, display_name=display_name)
        except IntegrityError:  # lost a race with a concurrent registration of the same address
            user = get_user_by_email(email)
    else:
        make_password(password)  # same hashing cost as creating a user
    if user is not None and user.is_active and not user.is_email_verified:
        send_code(user, OneTimeCode.Purpose.VERIFY_EMAIL)


def resend_verification(*, email: str) -> None:
    user = get_user_by_email(email)
    if user is not None and user.is_active and not user.is_email_verified:
        send_code(user, OneTimeCode.Purpose.VERIFY_EMAIL)


def verify_email(*, email: str, code: str) -> None:
    user = get_user_by_email(email)
    if user is None or not consume_code(user, OneTimeCode.Purpose.VERIFY_EMAIL, code):
        if user is None:
            consume_code(None, OneTimeCode.Purpose.VERIFY_EMAIL, code)  # same work as a real miss
        raise InvalidCode
    User.objects.filter(pk=user.pk, email_verified_at__isnull=True).update(email_verified_at=timezone.now())


def authenticate_credentials(*, email: str, password: str) -> User:
    user = get_user_by_email(email)
    if user is None:
        make_password(password)  # burn the same time as a real check
        raise InvalidCredentials
    if not user.check_password(password) or not user.is_active:
        raise InvalidCredentials
    if not user.is_email_verified and not settings.ALLOW_UNVERIFIED_LOGIN:
        raise InvalidCredentials
    update_last_login(User, user)
    return user


def request_password_reset(*, email: str) -> None:
    user = get_user_by_email(email)
    if user is not None and user.is_active:
        send_code(user, OneTimeCode.Purpose.PASSWORD_RESET)


def revoke_refresh_tokens(user: User) -> None:
    """Blacklist every outstanding refresh token, ending all sessions."""
    tokens = OutstandingToken.objects.filter(user=user).exclude(blacklistedtoken__isnull=False)
    BlacklistedToken.objects.bulk_create([BlacklistedToken(token=t) for t in tokens], ignore_conflicts=True)


def confirm_password_reset(*, email: str, code: str, new_password: str) -> None:
    user = get_user_by_email(email)
    if user is None or not consume_code(user, OneTimeCode.Purpose.PASSWORD_RESET, code):
        if user is None:
            consume_code(None, OneTimeCode.Purpose.PASSWORD_RESET, code)
        raise InvalidCode
    with transaction.atomic():
        user.set_password(new_password)
        if user.email_verified_at is None:  # the code proved control of the mailbox
            user.email_verified_at = timezone.now()
        user.save(update_fields=["password", "email_verified_at"])
        revoke_refresh_tokens(user)


def purge_stale_auth_data(*, code_retention: timedelta = timedelta(days=1)) -> dict[str, int]:
    """Delete spent auth rows: one-time codes and JWT bookkeeping that can no longer matter.

    A code is stale once it expired or was used, plus ``code_retention`` so a support lookup still
    finds yesterday's attempt. Outstanding/blacklisted JWT rows go once the token itself expired,
    the same rows SimpleJWT's ``flushexpiredtokens`` removes; doing it here keeps one entry point.
    """
    now = timezone.now()
    cutoff = now - code_retention
    codes, _ = OneTimeCode.objects.filter(Q(expires_at__lt=cutoff) | Q(used_at__lt=cutoff)).delete()
    # BlacklistedToken rows cascade from their OutstandingToken.
    tokens, _ = OutstandingToken.objects.filter(expires_at__lt=now).delete()
    return {"one_time_codes": codes, "outstanding_tokens": tokens}
