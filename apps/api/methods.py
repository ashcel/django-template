"""Helpers shared by the API views: account creation, OTP, log scrubbing."""

import logging
import random
import string
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.utils.timezone import now

from apps.accounts.consts import ACCOUNT_ROLE_USER
from apps.accounts.models import Account, AccountRole
from apps.api.authentication import token_pair_for_user
from config.exceptions import APIConflict

log = logging.getLogger(__name__)

SENSITIVE_KEYS = ["password", "password_confirm", "new_password", "token", "refresh", "access", "otp"]


def get_tokens_for_user(user) -> dict:
    """``{"access": ..., "refresh": ...}`` — what the login endpoint returns."""
    return token_pair_for_user(user)


def generate_otp(size=6, chars=None):
    if not chars:
        chars = string.ascii_letters + string.digits

    return "".join(random.choice(chars) for _ in range(size)).lower()


def issue_otp(model, actor, minutes=None):
    """Create a fresh OTP row of ``model`` for ``actor`` and return it."""
    minutes = minutes if minutes is not None else settings.OTP_EXPIRY_MINUTES

    return model.objects.create(
        actor=actor,
        otp=generate_otp(),
        expires_on=now() + timedelta(minutes=minutes),
    )


def send_otp_email(recipient, otp, subject="Your verification code"):
    """Plain-text OTP mail. Swap for a template/provider when you have one."""
    send_mail(
        subject=subject,
        message=f"Your verification code is {otp.otp}. It expires in {settings.OTP_EXPIRY_MINUTES} minutes.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[recipient],
        fail_silently=False,
    )


def clean_sensitive_data(data):
    """Redact credentials before a request body reaches the logs."""
    for key in SENSITIVE_KEYS:
        if key in data:
            data[key] = "****"

    return data


def create_account(username, password, role=None, first_name=None, last_name=None, display_name=None):
    """Create the User plus its Account profile in one step.

    ``username`` is the email address — the template treats them as the same
    thing, which is what the register/reset flows assume.
    """
    if User.objects.filter(username=username).exists():
        raise APIConflict(code="account_exists", message="This username is already taken")

    if role is None:
        role, _ = AccountRole.objects.get_or_create(label=ACCOUNT_ROLE_USER)

    user = User.objects.create_user(username=username, email=username, password=password)

    Account.objects.create(
        actor=user,
        display_name=display_name,
        first_name=first_name,
        last_name=last_name,
        account_role=role,
    )

    return user
