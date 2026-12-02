from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image as PILImage

from apps.media import methods
from apps.media.consts import (
    IMAGE_TYPE_RECTANGLE,
    IMAGE_TYPE_SQUARE,
    IMAGE_TYPE_VERTICAL_RECTANGLE,
    MEDIA_TYPE_DOCUMENT,
    MEDIA_TYPE_IMAGE,
    PLACEHOLDER_THUMBNAIL_URL,
    THUMBNAIL_SIZE,
)
from apps.media.models import Image, Media
from apps.media.validators import FileMediaValidator

PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def png_bytes(size=(40, 20), fmt="PNG") -> bytes:
    buffer = BytesIO()
    PILImage.new("RGB", size, "red").save(buffer, fmt)
    return buffer.getvalue()


def upload(name="pic.png", data=None, content_type="image/png"):
    return SimpleUploadedFile(name, data if data is not None else png_bytes(), content_type=content_type)


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def test_metadata_of_an_image_reads_dimensions():
    meta = methods.get_media_metadata(upload(), read_dimensions=True)

    assert (meta.file_type, meta.content_type, meta.file_extension) == (MEDIA_TYPE_IMAGE, "image/png", ".png")
    assert (meta.dimension_width, meta.dimension_height) == (40, 20)


def test_metadata_of_a_pdf_is_a_document_without_dimensions():
    meta = methods.get_media_metadata(upload("a.pdf", PDF, "application/pdf"), read_dimensions=True)

    assert meta.file_type == MEDIA_TYPE_DOCUMENT
    assert meta.dimension_width is None


def test_metadata_falls_back_to_libmagic_and_unknown_types_have_no_file_type():
    meta = methods.get_media_metadata(upload("a.txt", b"just some text", "text/plain"))

    assert meta.content_type == "text/plain"
    assert meta.file_type is None


def test_a_generic_sniff_trusts_the_client_only_for_3d_types():
    obj = upload("m.obj", b"v 0 0 0\n", "model/obj")
    assert methods.get_media_metadata(obj).file_type == "3d"

    sneaky = upload("m.txt", b"just some text", "application/pdf")
    assert methods.get_media_metadata(sneaky).file_type is None


def test_video_dimensions_degrade_to_none_for_garbage():
    assert methods.get_video_dimensions(upload("v.mp4", b"not a video", "video/mp4")) == (None, None)


@pytest.mark.django_db
def test_saving_an_image_fills_the_metadata():
    media = Media.objects.create(file=upload())

    assert media.file_type == MEDIA_TYPE_IMAGE
    assert media.file_size == len(png_bytes())
    assert media.metadata == {"width": 40, "height": 20, "extension": ".png"}
    assert media.url == media.file.url
    assert media.thumbnail_url == media.file.url
    assert str(media) == media.file_name


def test_url_and_thumbnail_fallbacks():
    assert Media(file_url="https://cdn.example.com/a.mp4").url == "https://cdn.example.com/a.mp4"
    assert Media().url is None
    assert Media().thumbnail_url == PLACEHOLDER_THUMBNAIL_URL
    assert Media(file_type="video", file=upload("v.mp4", b"x", "video/mp4")).thumbnail_url == PLACEHOLDER_THUMBNAIL_URL


@pytest.mark.django_db
def test_thumbnail_url_prefers_the_stored_thumbnail():
    media = Media.objects.create(file=upload(), thumbnail=upload("t.png"))

    assert media.thumbnail_url == media.thumbnail.url


def test_set_metadata_rejects_unknown_keys():
    media = Media(metadata={})
    media.set_metadata("width", 3)

    assert media.metadata == {"width": 3}
    with pytest.raises(ValueError, match="not allowed"):
        media.set_metadata("secret", 1)


def test_handle_media_creates_a_row_with_metadata(user):
    media = methods.handle_media(upload(), owner=user)

    assert media.owner == user
    assert media.metadata is not None
    assert media.metadata["width"] == 40


@pytest.mark.django_db
def test_image_model_url_and_str():
    assert Image(height=1, width=1).url == PLACEHOLDER_THUMBNAIL_URL
    image = Image.objects.create(file=upload(), height=20, width=40)

    assert image.url == image.file.url
    assert str(image) == str(image.public_id)


def test_validator_rejects_unsupported_content_types():
    validator = FileMediaValidator(content_types=["image/png"])

    with pytest.raises(ValidationError) as error:
        validator(upload("a.pdf", PDF, "application/pdf"))
    assert error.value.code == "content_type"
    assert validator(upload()) is not None


def test_validator_lets_empty_files_through_to_the_field_rules():
    empty = upload("e.png", b"")
    assert FileMediaValidator(content_types=["image/png"])(empty) is empty


def test_validator_enforces_size_bounds():
    data = upload()
    with pytest.raises(ValidationError) as too_big:
        FileMediaValidator(max_size=10)(data)
    with pytest.raises(ValidationError) as too_small:
        FileMediaValidator(min_size=10**6)(data)

    assert too_big.value.code == "max_size"
    assert too_small.value.code == "min_size"
    assert FileMediaValidator(max_size=10**6, min_size=1)(data) is data


def test_validator_applies_the_default_size_cap_to_images(monkeypatch):
    monkeypatch.setattr("apps.media.validators.MEDIA_MAX_SIZE_DEFAULT", 10)

    with pytest.raises(ValidationError) as error:
        FileMediaValidator(content_types=["image/png"])(upload())
    assert error.value.code == "max_size"


def test_validator_equality_supports_migrations():
    assert FileMediaValidator(max_size=1) == FileMediaValidator(max_size=1)
    assert FileMediaValidator(max_size=1) != FileMediaValidator(max_size=2)
    assert FileMediaValidator() != object()


def test_resize_image_scales_the_longest_side_and_keeps_small_images():
    big = methods.resize_image(upload(data=png_bytes((400, 200))), 100)
    tall = methods.resize_image(upload(data=png_bytes((200, 400))), 100)
    small = methods.resize_image(upload(), 100)

    assert big.size == (100, 50)
    assert tall.size == (50, 100)
    assert small.size == (40, 20)


def test_resize_image_upload_returns_a_jpeg_upload():
    resized = methods.resize_image_upload(upload(data=png_bytes((400, 200))), 100)

    assert resized.content_type == "image/jpeg"
    assert resized.name is not None
    assert resized.name.endswith(".jpg")
    assert PILImage.open(resized).size == (100, 50)


def test_image_dimension_helpers():
    assert methods.get_image_size(upload()) == (40, 20)
    assert methods.get_image_dimension_type(5, 5) == IMAGE_TYPE_SQUARE
    assert methods.get_image_dimension_type(6, 5) == IMAGE_TYPE_RECTANGLE
    assert methods.get_image_dimension_type(5, 6) == IMAGE_TYPE_VERTICAL_RECTANGLE


def test_exif_transpose_returns_a_readable_buffer():
    buffer = methods.exif_transpose(upload())

    assert PILImage.open(buffer).size == (40, 20)


@pytest.mark.parametrize(
    ("fmt", "content_type"),
    [("PNG", "image/png"), ("JPEG", "image/jpeg")],
)
def test_thumbnails_are_generated_and_bounded(fmt, content_type):
    source = upload(data=png_bytes((2000, 1000), fmt))
    buffer = methods.generate_thumbnail_from_image(source, content_type)

    assert buffer is not None
    assert max(PILImage.open(buffer).size) <= max(THUMBNAIL_SIZE)


def test_transparent_png_thumbnails_keep_alpha():
    raw = BytesIO()
    PILImage.new("P", (10, 10)).save(raw, "PNG", transparency=0)
    buffer = methods.generate_thumbnail_from_image(upload(data=raw.getvalue()), "image/png")

    assert buffer is not None
    assert PILImage.open(buffer).size == (10, 10)


def test_gif_thumbnails_resize_every_frame():
    frames = [PILImage.new("P", (300, 300), color) for color in (0, 1)]
    raw = BytesIO()
    frames[0].save(raw, "GIF", save_all=True, append_images=frames[1:])

    buffer = methods.generate_thumbnail_from_image(upload("a.gif", raw.getvalue(), "image/gif"), "image/gif")

    assert buffer is not None
    assert max(PILImage.open(buffer).size) <= max(THUMBNAIL_SIZE)


def test_thumbnail_failure_returns_none():
    assert methods.generate_thumbnail_from_image(upload(), "image/jpeg") is not None
    assert methods.generate_thumbnail_from_image(upload("a.gif", png_bytes(), "image/gif"), "image/gif") is None
