"""Delivery task on ``django.tasks``. Retries are plain re-enqueues (``apps.core.tasks.retry_on``)."""

import smtplib

from django.conf import settings
from django.core.mail import EmailMessage
from django.tasks import task
from django.utils import timezone

from apps.core.tasks import retry_on
from apps.notifications.models import EmailLog

MAX_ATTEMPTS = 3
TRANSIENT_ERRORS = (smtplib.SMTPException, OSError)


@task(takes_context=True)
@retry_on(*TRANSIENT_ERRORS, max_attempts=MAX_ATTEMPTS)
def deliver_email(log_id: int) -> None:
    """Send one logged email through the default ``MAILERS`` entry and record the outcome.

    The row is marked ``failed`` once ``MAX_ATTEMPTS`` transient errors are spent. Running it again for a
    row that is already sent does nothing.
    """
    log = EmailLog.objects.filter(pk=log_id).first()
    if log is None or log.status == EmailLog.Status.SENT:
        return
    log.attempts += 1
    try:
        EmailMessage(log.subject, log.body, settings.DEFAULT_FROM_EMAIL, [log.to_email]).send(fail_silently=False)
    except TRANSIENT_ERRORS as exc:
        log.error = repr(exc)
        if log.attempts >= MAX_ATTEMPTS:
            log.status = EmailLog.Status.FAILED
        log.save(update_fields=["attempts", "error", "status", "updated_at"])
        raise
    log.status = EmailLog.Status.SENT
    log.sent_at = timezone.now()
    log.error = ""
    log.save(update_fields=["attempts", "error", "status", "sent_at", "updated_at"])
