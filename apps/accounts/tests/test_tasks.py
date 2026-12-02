import pytest
from django.core import mail

from apps.accounts.models import OneTimeCode
from apps.accounts.tasks import send_code_email
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("purpose", list(OneTimeCode.Purpose))
def test_task_mails_the_code(purpose):
    user = UserFactory(email="jane@example.com")
    send_code_email.enqueue(user_id=user.pk, purpose=str(purpose), code="123456")
    assert mail.outbox[0].to == ["jane@example.com"]
    assert "123456" in mail.outbox[0].body


def test_task_skips_missing_or_inactive_users():
    gone = UserFactory(is_active=False)
    send_code_email.enqueue(user_id=gone.pk, purpose="verify_email", code="123456")
    send_code_email.enqueue(user_id=999_999, purpose="verify_email", code="123456")
    assert mail.outbox == []


def test_email_is_only_sent_after_commit(django_capture_on_commit_callbacks):
    from apps.accounts.services import send_code

    user = UserFactory()
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        send_code(user, OneTimeCode.Purpose.VERIFY_EMAIL)
        assert mail.outbox == []
    assert len(callbacks) == 1
