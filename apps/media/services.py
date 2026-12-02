"""Write side: turn an upload into a ``Media`` row."""

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile

from apps.accounts.models import User
from apps.media.consts import MEDIA_TYPE_IMAGE
from apps.media.methods import generate_thumbnail_from_image, get_media_metadata, handle_media
from apps.media.models import Media


def upload_media(upload: UploadedFile, owner: User) -> Media:
    """Store ``upload`` for ``owner``; images also get a thumbnail.

    The field validator already rejected unsupported content types, so the sniffed type is known here.
    """
    metadata = get_media_metadata(upload)
    thumbnail = None
    if metadata.file_type == MEDIA_TYPE_IMAGE:
        buffer = generate_thumbnail_from_image(upload, metadata.content_type)
        if buffer is not None:
            thumbnail = ContentFile(buffer.getvalue(), name=f"thumb{metadata.file_extension or '.png'}")
    return handle_media(upload, thumbnail=thumbnail, owner=owner)


def delete_media(media: Media) -> None:
    """Delete the row and the stored files behind it."""
    if media.file:
        media.file.delete(save=False)
    if media.thumbnail:
        media.thumbnail.delete(save=False)
    media.delete()
