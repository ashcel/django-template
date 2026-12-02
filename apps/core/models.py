"""Abstract base models shared by every app. This app has no tables of its own."""

import uuid

from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    """``created_at`` / ``updated_at``. No default ordering: order explicitly per query or view."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class PublicIdModel(models.Model):
    """Keeps the ``BigAutoField`` pk for joins and exposes ``public_id`` through the API.

    Move the default to ``uuid.uuid7`` once the project runs on Python 3.14.
    """

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    class Meta:
        abstract = True


class BaseModel(TimeStampedModel, PublicIdModel):
    """What most concrete models inherit from."""

    class Meta:
        abstract = True


class OwnedModel(models.Model):
    """Adds an ``owner`` FK. Use it only where ownership is real, not on every table.

    ``BaseREST.owner_field``, ``IsOwner`` and ``SelfOwnedFilter`` all default to ``owner``.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        abstract = True
