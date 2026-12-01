from django.utils.timezone import now

from apps.accounts.models import OTPToken


def mark_as_used(otp: OTPToken):
    """Burn a one-time code so it cannot be replayed."""
    otp.used_on = now()
    otp.save(update_fields=["used_on", "updated_on"])
