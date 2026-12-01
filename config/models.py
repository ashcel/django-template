"""Abstract base models shared by every app."""

import uuid
from abc import ABCMeta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.db import models
from django.db.models.fields.files import ImageFieldFile


def make_object_id():
    """Public, non-sequential identifier exposed by the API instead of the pk."""
    return uuid.uuid4().hex


class BaseModel(models.Model):
    """Every concrete model should inherit from this.

    ``uid`` is what the API exposes — the auto-increment pk never leaves the
    database. ``actor`` is the user that owns/created the row and is what
    ``BaseREST.owner_field`` and ``SelfOwnedFilter`` key off.
    """

    uid = models.CharField(default=make_object_id, db_index=True, max_length=32)
    created_on = models.DateTimeField(auto_now_add=True)
    updated_on = models.DateTimeField(auto_now=True)
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        abstract = True
        ordering = ["-created_on"]


class BaseSharedFieldsModel(BaseModel):
    """BaseModel plus the title/description pair most content models need."""

    title = models.CharField(max_length=150, null=True, blank=True)
    description = models.TextField(null=True, blank=True)

    class Meta:
        abstract = True
        ordering = ["-created_on"]

    def __str__(self):
        return self.title or self.uid


class AbstractModelMeta(ABCMeta, type(models.Model)):
    """Metaclass that lets a model also be an abc.ABC."""


class ABCModel(models.Model, metaclass=AbstractModelMeta):
    class Meta:
        abstract = True


class CustomImageFieldFile(ImageFieldFile):
    """Applies the EXIF orientation before storing, so uploads are never sideways."""

    def save(self, name, content, save):
        ret_content = content
        if ret_content and ret_content.file:
            from apps.media.methods import exif_transpose

            file = exif_transpose(
                ret_content.file,
                **({"format": ret_content.image.format} if hasattr(ret_content, "image") else {}),
            )
            ret_content = InMemoryUploadedFile(
                file=file,
                field_name=self.field.name,
                name=ret_content.name,
                content_type=ret_content.content_type,
                size=file.tell(),
                charset=ret_content.charset,
            )

        return super().save(name, ret_content, save)


class CustomImageField(models.ImageField):
    attr_class = CustomImageFieldFile
