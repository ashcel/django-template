import pytest

from apps.accounts.tests.factories import UserFactory
from apps.media.models import Media

pytestmark = pytest.mark.django_db


def test_base_model_provides_public_id_and_timestamps():
    media = Media.objects.create(file_name="a.png")

    assert media.public_id
    assert media.created_at <= media.updated_at
    assert Media.objects.create(file_name="b.png").public_id != media.public_id


def test_updated_at_moves_on_save_and_created_at_does_not():
    media = Media.objects.create(file_name="a.png")
    created, updated = media.created_at, media.updated_at

    media.file_name = "b.png"
    media.save()

    assert media.created_at == created
    assert media.updated_at > updated


def test_owned_model_owner_is_optional_and_nulled_with_the_user():
    owner = UserFactory()
    media = Media.objects.create(file_name="a.png", owner=owner)
    owner.delete()
    media.refresh_from_db()

    assert media.owner is None
