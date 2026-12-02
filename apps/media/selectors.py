"""Read side: querysets with the joins the serializer needs, so FETCH_RAISE stays quiet."""

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.media.models import Media


def media_for(user: User) -> QuerySet[Media]:
    """Every file the user uploaded."""
    return Media.objects.filter(owner=user).select_related("owner")
