"""Background jobs for accounts, on Django's built-in ``django.tasks``."""

from django.conf import settings
from django.core.mail import send_mail
from django.tasks import task

from apps.accounts.models import OneTimeCode, User

_COPY = {
    OneTimeCode.Purpose.VERIFY_EMAIL: ("Verify your email address", "Your verification code is {code}."),
    OneTimeCode.Purpose.PASSWORD_RESET: ("Reset your password", "Your password reset code is {code}."),
}


@task
def send_code_email(user_id: int, purpose: str, code: str) -> None:
    """Mail a one-time code. The code is a task argument, so a queue backend stores it until the job runs."""
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is None:
        return
    subject, template = _COPY[OneTimeCode.Purpose(purpose)]
    body = (
        f"{template.format(code=code)}\n\n"
        f"It expires in {settings.OTP_EXPIRY_MINUTES} minutes. If you did not ask for it, ignore this email."
    )
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email])
