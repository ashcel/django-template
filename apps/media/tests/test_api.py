from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.media import services
from apps.media.models import Media
from apps.media.tests.test_media import PDF, png_bytes

URL = "/api/v1/media/"


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def post_file(client: APIClient, name: str, data: bytes, content_type: str):
    return client.post(URL, {"file": SimpleUploadedFile(name, data, content_type=content_type)}, format="multipart")


def test_upload_creates_a_media_row_with_thumbnail_and_metadata(auth_client, user):
    response = post_file(auth_client, "pic.png", png_bytes((40, 20)), "image/png")

    assert response.status_code == 201
    body = response.json()
    assert body["file_type"] == "image"
    assert body["metadata"]["width"] == 40
    assert body["owner"] == str(user.public_id)
    assert "file" not in body
    media = Media.objects.get(public_id=body["public_id"])
    assert media.thumbnail
    assert Path(media.thumbnail.path).exists()


def test_upload_of_a_document_has_no_thumbnail(auth_client):
    response = post_file(auth_client, "a.pdf", PDF, "application/pdf")

    assert response.status_code == 201
    assert response.json()["file_type"] == "document"
    assert not Media.objects.get().thumbnail


def test_unsupported_content_is_rejected_with_a_field_error(auth_client):
    response = post_file(auth_client, "a.txt", b"just some text", "text/plain")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert "file" in response.json()["error"]["fields"]
    assert not Media.objects.exists()


def test_missing_file_is_a_validation_error(auth_client):
    response = auth_client.post(URL, {}, format="multipart")

    assert response.status_code == 400
    assert "file" in response.json()["error"]["fields"]


def test_anonymous_cannot_upload_or_list(api_client):
    assert post_file(api_client, "pic.png", png_bytes(), "image/png").status_code == 401
    assert api_client.get(URL).status_code == 401


def test_list_and_retrieve_are_scoped_to_the_owner(auth_client, user):
    mine = services.upload_media(SimpleUploadedFile("m.png", png_bytes(), content_type="image/png"), user)
    theirs = services.upload_media(SimpleUploadedFile("t.png", png_bytes(), content_type="image/png"), UserFactory())

    listed = auth_client.get(URL).json()
    assert [row["public_id"] for row in listed["results"]] == [str(mine.public_id)]
    assert auth_client.get(f"{URL}{mine.public_id}/").status_code == 200
    assert auth_client.get(f"{URL}{theirs.public_id}/").status_code == 404


def test_delete_removes_row_and_stored_files(auth_client, user: User):
    media = services.upload_media(SimpleUploadedFile("m.png", png_bytes(), content_type="image/png"), user)
    file_path, thumb_path = Path(media.file.path), Path(media.thumbnail.path)

    assert auth_client.delete(f"{URL}{media.public_id}/").status_code == 204

    assert not Media.objects.exists()
    assert not file_path.exists()
    assert not thumb_path.exists()


def test_delete_of_a_row_without_files_works(user: User):
    media = Media.objects.create(file_name="x.png", owner=user)

    services.delete_media(media)

    assert not Media.objects.exists()
