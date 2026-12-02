from typing import Any

from django.db import models

from apps.core.models import BaseModel, OwnedModel
from apps.media.consts import (
    ALL_MEDIA_ACCEPTED,
    IMAGE_TYPE_CHOICES,
    IMAGE_TYPE_RECTANGLE,
    MEDIA_METADATA_EXTENSION,
    MEDIA_METADATA_FIELDS,
    MEDIA_METADATA_HEIGHT,
    MEDIA_METADATA_WIDTH,
    MEDIA_STATUS_CHOICES,
    MEDIA_STATUS_READY,
    MEDIA_TYPE_CHOICES,
    MEDIA_TYPE_IMAGE,
    PLACEHOLDER_THUMBNAIL_URL,
)
from apps.media.methods import get_media_metadata
from apps.media.validators import FileMediaValidator


class Media(BaseModel, OwnedModel):
    """Any uploaded file — image, video, audio, 3D model or document.

    ``file_url`` lets a row point at an externally hosted asset (a CDN or a
    streaming provider) instead of a local file.
    """

    file = models.FileField(
        upload_to="media",
        null=True,
        blank=True,
        validators=[FileMediaValidator(content_types=ALL_MEDIA_ACCEPTED)],
    )
    file_url = models.CharField(max_length=1000, blank=True)
    metadata = models.JSONField(default=dict, null=True, blank=True)
    thumbnail = models.ImageField(upload_to="thumbnails", null=True, blank=True)
    file_name = models.CharField(max_length=600, blank=True)
    file_size = models.IntegerField(null=True, blank=True)
    file_type = models.CharField(max_length=32, choices=MEDIA_TYPE_CHOICES, default=MEDIA_TYPE_IMAGE)
    status = models.CharField(max_length=32, default=MEDIA_STATUS_READY, choices=MEDIA_STATUS_CHOICES)

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.file_type == MEDIA_TYPE_IMAGE and self.file:
            metadata = get_media_metadata(media=self.file, read_dimensions=True)

            self.file_name = self.file.name or ""
            self.file_size = metadata.size
            self.file_type = metadata.file_type or MEDIA_TYPE_IMAGE

            self.metadata = {
                MEDIA_METADATA_WIDTH: metadata.dimension_width,
                MEDIA_METADATA_HEIGHT: metadata.dimension_height,
                MEDIA_METADATA_EXTENSION: metadata.file_extension,
            }

        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.file_name}"

    def set_metadata(self, key: str, value: Any) -> None:
        if key not in MEDIA_METADATA_FIELDS:
            raise ValueError(f"Key {key} not allowed in metadata")

        if self.metadata is None:
            self.metadata = {}
        self.metadata[key] = value

    @property
    def thumbnail_url(self) -> str:
        if self.thumbnail:
            return self.thumbnail.url
        if self.file_type == MEDIA_TYPE_IMAGE and self.file:
            return self.file.url
        return PLACEHOLDER_THUMBNAIL_URL

    @property
    def url(self) -> str | None:
        if self.file_url:
            return self.file_url
        if self.file:
            return self.file.url
        return None


class Image(BaseModel, OwnedModel):
    """A plain image with its dimensions cached for layout decisions."""

    file = models.ImageField(upload_to="image", null=True, blank=True)
    height = models.IntegerField()
    width = models.IntegerField()
    type = models.CharField(max_length=32, default=IMAGE_TYPE_RECTANGLE, choices=IMAGE_TYPE_CHOICES)

    def __str__(self) -> str:
        return str(self.public_id)

    @property
    def url(self) -> str | None:
        if self.file:
            return self.file.url
        return PLACEHOLDER_THUMBNAIL_URL
