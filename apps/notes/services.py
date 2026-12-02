"""Write side: business rules live here and raise ``apps.core.exceptions`` errors."""

from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.notes.models import Note


def archive_note(note: Note) -> Note:
    if note.archived_at is not None:
        raise BusinessRuleError("This note is already archived.", code="already_archived")
    note.archived_at = timezone.now()
    note.save(update_fields=["archived_at", "updated_at"])
    return note
