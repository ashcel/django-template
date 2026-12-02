"""Public entry point of the module: ``send_email``."""

from django.db import transaction

from apps.accounts.models import User
from apps.notifications.models import EmailLog
from apps.notifications.tasks import deliver_email


def send_email(to_email: str, subject: str, body: str, *, kind: str = "", user: User | None = None) -> EmailLog:
    """Log an email and queue its delivery once the surrounding transaction commits.

    ::

        from apps.notifications.services import send_email

        send_email(user.email, "Welcome", "Thanks for joining.", kind="welcome", user=user)
    """
    log = EmailLog.objects.create(to_email=to_email, subject=subject, body=body, kind=kind, user=user)
    transaction.on_commit(lambda: deliver_email.enqueue(log_id=log.pk))
    return log
