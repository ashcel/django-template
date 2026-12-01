"""Test-only model (installed by ``config.settings.test`` alone).

The api and core tests need a concrete ``BaseModel`` + ``OwnedModel``. Using an optional module's model
for that would break them when the module is deleted.
"""

from django.db import models

from apps.core.models import BaseModel, OwnedModel


class Item(BaseModel, OwnedModel):
    name = models.CharField(max_length=600, blank=True)

    def __str__(self) -> str:
        return self.name
