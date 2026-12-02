import pytest

from apps.accounts.tests.factories import UserFactory
from tests.sample.models import Item

pytestmark = pytest.mark.django_db


def test_base_model_provides_public_id_and_timestamps():
    media = Item.objects.create(name="a.png")

    assert media.public_id
    assert media.created_at <= media.updated_at
    assert Item.objects.create(name="b.png").public_id != media.public_id


def test_updated_at_moves_on_save_and_created_at_does_not():
    media = Item.objects.create(name="a.png")
    created, updated = media.created_at, media.updated_at

    media.name = "b.png"
    media.save()

    assert media.created_at == created
    assert media.updated_at > updated


def test_owned_model_owner_is_optional_and_nulled_with_the_user():
    owner = UserFactory()
    media = Item.objects.create(name="a.png", owner=owner)
    owner.delete()
    media.refresh_from_db()

    assert media.owner is None
