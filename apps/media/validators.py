from collections.abc import Sequence
from typing import Any

from django.core.exceptions import ValidationError
from django.template.defaultfilters import filesizeformat
from django.utils.deconstruct import deconstructible

from apps.media.consts import (
    MEDIA_ACCEPTED_3D,
    MEDIA_ACCEPTED_AUDIO,
    MEDIA_ACCEPTED_VIDEO,
    MEDIA_MAX_SIZE_3D,
    MEDIA_MAX_SIZE_AUDIO,
    MEDIA_MAX_SIZE_DEFAULT,
    MEDIA_MAX_SIZE_VIDEO,
)
from apps.media.methods import get_media_metadata


@deconstructible
class FileMediaValidator:
    """Rejects uploads by sniffed content type and by size, per media type."""

    error_messages = {
        "max_size": "Ensure this file size is not greater than %(max_size)s. Your file size is %(size)s.",
        "min_size": "Ensure this file size is not less than %(min_size)s. Your file size is %(size)s.",
        "content_type": "Files of type %(content_type)s are not supported.",
    }

    def __init__(
        self, max_size: int | None = None, min_size: int | None = None, content_types: Sequence[str] = ()
    ) -> None:
        self.max_size = max_size
        self.min_size = min_size
        self.content_types = content_types

    def __call__(self, data: Any) -> Any:
        max_size = self.max_size

        if self.content_types:
            content_type = get_media_metadata(data).content_type

            # An empty file has nothing to sniff — let the field's own
            # required/blank rules decide.
            if content_type == "application/x-empty":
                return data

            if content_type not in self.content_types:
                params = {"content_type": content_type}
                raise ValidationError(self.error_messages["content_type"], "content_type", params)

            if content_type in MEDIA_ACCEPTED_VIDEO:
                max_size = MEDIA_MAX_SIZE_VIDEO
            elif content_type in MEDIA_ACCEPTED_AUDIO:
                max_size = MEDIA_MAX_SIZE_AUDIO
            elif content_type in MEDIA_ACCEPTED_3D:
                max_size = MEDIA_MAX_SIZE_3D
            elif max_size is None:
                max_size = MEDIA_MAX_SIZE_DEFAULT

        if max_size is not None and data.size > max_size:
            params = {
                "max_size": filesizeformat(max_size),
                "size": filesizeformat(data.size),
            }
            raise ValidationError(self.error_messages["max_size"], "max_size", params)

        if self.min_size is not None and data.size < self.min_size:
            params = {
                "min_size": filesizeformat(self.min_size),
                "size": filesizeformat(data.size),
            }
            raise ValidationError(self.error_messages["min_size"], "min_size", params)

        return data

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, FileMediaValidator)
            and self.max_size == other.max_size
            and self.min_size == other.min_size
            and self.content_types == other.content_types
        )
