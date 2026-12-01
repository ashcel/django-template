"""Serializer building blocks shared by every app."""

import uuid
from typing import Any

from django.db.models import Model
from rest_framework import serializers


class PublicIdRelatedField(serializers.SlugRelatedField):
    """Represents a relation by the target's ``public_id``; the integer pk never leaves the database.

    ::

        owner = PublicIdRelatedField(queryset=User.objects.all())
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(slug_field="public_id", **kwargs)

    def to_internal_value(self, data: Any) -> Model:
        try:
            uuid.UUID(str(data))
        except ValueError:
            self.fail("invalid")
        instance: Model = super().to_internal_value(data)
        return instance

    def to_representation(self, obj: Any) -> str:
        return str(super().to_representation(obj))


class BaseModelSerializer(serializers.ModelSerializer):
    """ModelSerializer for models inheriting ``apps.core.models.BaseModel``.

    Exposes ``public_id``, ``created_at`` and ``updated_at`` read-only::

        class ArticleSerializer(BaseModelSerializer):
            class Meta(BaseModelSerializer.Meta):
                model = Article
                fields = [*BaseModelSerializer.Meta.fields, "title", "body"]
    """

    class Meta:
        fields = ["public_id", "created_at", "updated_at"]
        read_only_fields = ["public_id", "created_at", "updated_at"]
