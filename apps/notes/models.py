"""Example resource. Delete the app when you no longer need the reference (see docs/example-notes.md)."""

from django.db import models

from apps.core.models import BaseModel, OwnedModel


class Note(BaseModel, OwnedModel):
    title = models.CharField(max_length=150)
    body = models.TextField(blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return self.title
