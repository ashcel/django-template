import smtplib

import pytest
from django.core import mail
from django.test import override_settings

from apps.accounts.tests.factories import UserFactory
from apps.notifications.models import EmailLog
from apps.notifications.services import send_email
from apps.notifications.tasks import MAX_ATTEMPTS, deliver_email

pytestmark = pytest.mark.django_db


def test_send_email_logs_and_delivers_after_commit(django_capture_on_commit_callbacks):
    user = UserFactory()
    with django_capture_on_commit_callbacks(execute=True):
        log = send_email(user.email, "Hello", "Body text", kind="welcome", user=user)
        assert mail.outbox == []  # nothing leaves before the transaction commits

    log.refresh_from_db()
    assert log.status == EmailLog.Status.SENT
    assert (log.attempts, log.error) == (1, "")
    assert log.sent_at is not None
    assert [(m.subject, m.to, m.body) for m in mail.outbox] == [("Hello", [user.email], "Body text")]
    assert str(log) == f"welcome to {user.email} (sent)"


def test_a_rolled_back_transaction_sends_nothing(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        send_email("a@example.com", "Hi", "x")
    callbacks.clear()  # the transaction rolled back, so the callbacks never run

    assert mail.outbox == []
    assert EmailLog.objects.get().status == EmailLog.Status.QUEUED


def test_sent_rows_are_not_sent_twice(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        log = send_email("a@example.com", "Hi", "x")

    deliver_email.enqueue(log_id=log.pk)

    assert len(mail.outbox) == 1


def test_a_missing_row_is_ignored():
    deliver_email.enqueue(log_id=999999)

    assert mail.outbox == []


def test_transient_failures_retry_then_mark_failed(monkeypatch, django_capture_on_commit_callbacks):
    def boom(self, fail_silently=False):
        raise smtplib.SMTPServerDisconnected("down")

    monkeypatch.setattr("django.core.mail.EmailMessage.send", boom)
    with django_capture_on_commit_callbacks(execute=True):
        log = send_email("a@example.com", "Hi", "x")

    log.refresh_from_db()
    assert log.status == EmailLog.Status.FAILED
    assert log.attempts == MAX_ATTEMPTS
    assert "SMTPServerDisconnected" in log.error
    assert mail.outbox == []


def test_recovery_after_a_transient_failure_marks_sent(monkeypatch, django_capture_on_commit_callbacks):
    from django.core.mail import EmailMessage

    real_send = EmailMessage.send
    calls = []

    def flaky(self, fail_silently=False):
        calls.append(1)
        if len(calls) == 1:
            raise OSError("blip")
        return real_send(self, fail_silently)

    monkeypatch.setattr(EmailMessage, "send", flaky)
    with django_capture_on_commit_callbacks(execute=True):
        log = send_email("a@example.com", "Hi", "x")

    log.refresh_from_db()
    assert (log.status, log.attempts, log.error) == (EmailLog.Status.SENT, 2, "")
    assert len(mail.outbox) == 1


@override_settings(DEFAULT_FROM_EMAIL="team@example.com")
def test_from_address_comes_from_settings(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        send_email("a@example.com", "Hi", "x")

    assert mail.outbox[0].from_email == "team@example.com"


def test_admin_log_is_read_only(admin_client):
    log = EmailLog.objects.create(to_email="a@example.com", subject="Hi", body="x")

    assert admin_client.get("/admin/notifications/emaillog/").status_code == 200
    assert admin_client.get(f"/admin/notifications/emaillog/{log.pk}/change/").status_code == 200
    assert admin_client.get("/admin/notifications/emaillog/add/").status_code == 403
    response = admin_client.post(f"/admin/notifications/emaillog/{log.pk}/change/", {"subject": "changed"})
    assert response.status_code == 403
