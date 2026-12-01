"""Upload helpers: sniff metadata, resize, generate thumbnails.

``python-magic`` needs libmagic on the host (``apt install libmagic1``), and
video dimensions need ``ffprobe`` from ffmpeg. Both failures degrade to
``None`` rather than raising.
"""

import json
import logging
import subprocess
import tempfile
import uuid
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

import filetype
import magic
from django.core.files import File
from django.core.files.images import get_image_dimensions
from django.core.files.uploadedfile import InMemoryUploadedFile
from ffmpy import FFprobe
from PIL import Image, ImageOps, ImageSequence

from apps.media.consts import (
    IMAGE_TYPE_LEADERBOARD,
    IMAGE_TYPE_RECTANGLE,
    IMAGE_TYPE_SQUARE,
    IMAGE_TYPE_VERTICAL_RECTANGLE,
    MEDIA_ACCEPTED_3D,
    MEDIA_ACCEPTED_AUDIO,
    MEDIA_ACCEPTED_DOCUMENTS,
    MEDIA_ACCEPTED_IMAGE,
    MEDIA_ACCEPTED_VIDEO,
    MEDIA_METADATA_EXTENSION,
    MEDIA_METADATA_HEIGHT,
    MEDIA_METADATA_WIDTH,
    MEDIA_TYPE_3D,
    MEDIA_TYPE_AUDIO,
    MEDIA_TYPE_DOCUMENT,
    MEDIA_TYPE_IMAGE,
    MEDIA_TYPE_VIDEO,
    THUMBNAIL_SIZE,
)

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.media.models import Media


class MediaMetadata(NamedTuple):
    size: int
    file_type: str | None
    content_type: str
    file_extension: str
    dimension_width: int | None
    dimension_height: int | None


log = logging.getLogger(__name__)


def get_video_dimensions(file: File) -> tuple[int | None, int | None]:
    width, height = None, None
    try:
        # Save the first 100KB to a real file — ffprobe can't read a byte stream.
        with tempfile.NamedTemporaryFile(suffix=file.name) as temp_file:
            temp_filename = temp_file.name
            file.seek(0)
            data = file.read(100 * 1024)
            temp_file.write(data)

            tup_resp = FFprobe(
                inputs={temp_filename: None},
                global_options=[
                    "-v",
                    "quiet",
                    "-print_format",
                    "json",
                    "-show_format",
                    "-show_streams",
                    "-select_streams",
                    "v",
                ],
            ).run(stdout=subprocess.PIPE)

            meta = json.loads((tup_resp[0] or b"{}").decode("utf-8"))["streams"][0]
            width = meta["width"]
            height = meta["height"]

            temp_file.close()
    except Exception as e:
        log.error("Unable getting video metadata: %s", e)

    file.seek(0)
    return width, height


def get_media_metadata(media: File, read_dimensions: bool = False) -> MediaMetadata:
    # Make sure we start from the beginning.
    media.seek(0)

    size = media.size

    # Sometimes filetype fails to determine the mime correctly, and vice versa.
    content_type = filetype.guess_mime(media.read(4096))
    if not content_type:
        media.seek(0)
        content_type = magic.from_buffer(media.read(4096), mime=True)

    media.seek(0)

    # Python can't detect 3D formats, but browsers send the right mime. Only
    # trust the client's value when the sniffed type is the generic fallback,
    # so a content-type header alone can't smuggle an unexpected file through.
    if (
        content_type in ("text/plain", "application/octet-stream")
        and getattr(media, "content_type", None) in MEDIA_ACCEPTED_3D
    ):
        content_type = str(getattr(media, "content_type"))  # noqa: B009

    if content_type in MEDIA_ACCEPTED_VIDEO:
        file_type = MEDIA_TYPE_VIDEO
    elif content_type in MEDIA_ACCEPTED_AUDIO:
        file_type = MEDIA_TYPE_AUDIO
    elif content_type in MEDIA_ACCEPTED_3D:
        file_type = MEDIA_TYPE_3D
    elif content_type in MEDIA_ACCEPTED_IMAGE:
        file_type = MEDIA_TYPE_IMAGE
    elif content_type in MEDIA_ACCEPTED_DOCUMENTS:
        file_type = MEDIA_TYPE_DOCUMENT
    else:
        file_type = None

    file_extension = Path(media.name or "").suffix

    dimension_width: int | None = None
    dimension_height: int | None = None
    if read_dimensions:
        if file_type == MEDIA_TYPE_IMAGE:
            dimension_width, dimension_height = get_image_dimensions(media)
        elif file_type == MEDIA_TYPE_VIDEO:
            dimension_width, dimension_height = get_video_dimensions(media)

    return MediaMetadata(
        size,
        file_type,
        content_type,
        file_extension,
        dimension_width,
        dimension_height,
    )


def handle_media(media_file: File, thumbnail: File | None = None, owner: "User | None" = None) -> "Media":
    """Create a Media row from an uploaded file, filling in the metadata."""
    from apps.media.models import Media

    metadata = get_media_metadata(media=media_file, read_dimensions=True)

    media = Media.objects.create(
        file=media_file,
        file_name=media_file.name or "",
        file_size=metadata.size,
        file_type=metadata.file_type or MEDIA_TYPE_IMAGE,
        thumbnail=thumbnail,
        owner=owner,
    )

    media.set_metadata(MEDIA_METADATA_WIDTH, metadata.dimension_width)
    media.set_metadata(MEDIA_METADATA_HEIGHT, metadata.dimension_height)
    media.set_metadata(MEDIA_METADATA_EXTENSION, metadata.file_extension)
    media.save()

    return media


def resize_image(image: Any, max_size: int) -> Any:
    """Scale an image down so its longest side is ``max_size``, keeping aspect."""
    with Image.open(image) as opened:
        img: Any = opened
        width, height = img.size

        # Skip if already smaller than max.
        if width < max_size and height < max_size:
            return img

        aspect_ratio = width / height

        if width > height:
            new_width = max_size
            new_height = int(max_size / aspect_ratio)
        else:
            new_width = int(max_size * aspect_ratio)
            new_height = max_size

        img = img.resize((new_width, new_height))
        img = img.convert("RGB")
        return img


def resize_image_upload(value: InMemoryUploadedFile, max_size: int) -> InMemoryUploadedFile:
    """Resize an upload in place — use it from a serializer's ``validate_<field>``."""
    img_file = BytesIO()
    img = resize_image(value, max_size)
    img.save(img_file, format="JPEG")

    file_size = img_file.tell()
    img_file.seek(0)

    return InMemoryUploadedFile(
        img_file,
        field_name="ImageField",
        name=f"{uuid.uuid4()}.jpg",
        content_type="image/jpeg",
        size=file_size,
        charset=None,
    )


def get_image_size(image: Any) -> tuple[int | None, int | None]:
    width, height = get_image_dimensions(image)
    return width, height


def get_image_dimension_type(length: int, width: int) -> str:
    if length == width:
        return IMAGE_TYPE_SQUARE
    elif length > width:
        return IMAGE_TYPE_RECTANGLE
    elif width > length:
        return IMAGE_TYPE_VERTICAL_RECTANGLE
    else:
        return IMAGE_TYPE_LEADERBOARD


def exif_transpose(file: Any, format: str = "JPEG") -> BytesIO:
    """Bake the EXIF orientation into the pixels so viewers agree on up."""
    image: Any = Image.open(file)
    image = ImageOps.exif_transpose(image)

    buffer = BytesIO()
    image.save(buffer, format=format)
    buffer.seek(0)
    return buffer


def generate_thumbnail_from_image(
    file: Any, content_type: str, thumbnail_size: tuple[int, int] = THUMBNAIL_SIZE
) -> BytesIO | None:
    image: Any = Image.open(file)

    try:
        buffer = BytesIO()
        if content_type == "image/gif":
            buffer = resize_gif(image)
        else:
            image = ImageOps.exif_transpose(image)
            image.thumbnail(thumbnail_size, Image.Resampling.LANCZOS)

            if content_type == "image/png":
                image = image.convert("RGBA") if image.info.get("transparency") else image.convert("RGB")
                image.save(buffer, "PNG", quality=80)
            else:
                image.convert("RGB").save(buffer, "JPEG", quality=80)
    except Exception as e:
        log.error("Thumbnail generation failed %s", e)
        return None

    file.seek(0)
    return buffer


def resize_gif(source: Any) -> BytesIO:
    frames = list(_thumbnail_frames(source))
    output_image = frames[0]
    buffer = BytesIO()

    output_image.save(
        buffer,
        save_all=True,
        format="GIF",
        append_images=frames[1:],
        disposal=source.disposal_method,
        **source.info,
        quality=80,
    )

    output_image.close()

    return buffer


def _thumbnail_frames(image: Any) -> Iterator[Any]:
    for frame in ImageSequence.Iterator(image):
        new_frame = frame.copy()
        new_frame.thumbnail(THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
        yield new_frame
