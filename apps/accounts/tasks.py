"""Background jobs for the accounts app.

The template ships without a task queue. Wire this module up to Celery, RQ,
Cloud Tasks or django-q and call these from the API layer.
"""

import logging

log = logging.getLogger(__name__)


def cleanup_expired_otps():
    """Delete OTP rows that are spent or past their expiry."""
    from django.utils.timezone import now

    from apps.accounts.models import AccountCreationOTP, ResetPasswordOTP

    deleted = 0
    for model in (AccountCreationOTP, ResetPasswordOTP):
        count, _ = model.objects.filter(expires_on__lt=now()).delete()
        deleted += count

    log.info("expired otp cleanup deleted=%s", deleted)
    return deleted
