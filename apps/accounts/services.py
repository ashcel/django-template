"""Write-side functions for accounts."""

from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from apps.accounts.models import User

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
