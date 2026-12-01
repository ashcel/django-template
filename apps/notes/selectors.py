"""Read side: querysets with the joins the serializer needs, so FETCH_RAISE stays quiet."""

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.notes.models import Note


def notes_for(user: User) -> QuerySet[Note]:
    """Every note the user owns, archived ones included."""
    return Note.objects.filter(owner=user).select_related("owner")
