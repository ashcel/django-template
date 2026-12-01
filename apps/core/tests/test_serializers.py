import pytest
from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.core.serializers import PublicIdRelatedField

pytestmark = pytest.mark.django_db


class _Probe(serializers.Serializer):
    user = PublicIdRelatedField(queryset=User.objects.all())


def test_represents_the_relation_by_public_id():
    user = UserFactory()

    assert _Probe({"user": user}).data == {"user": str(user.public_id)}


def test_accepts_a_public_id_and_resolves_the_instance():
    user = UserFactory()
    probe = _Probe(data={"user": str(user.public_id)})

    assert probe.is_valid(), probe.errors
    assert probe.validated_data["user"] == user


@pytest.mark.parametrize("value", ["not-a-uuid", "123", "6f1c2d3e-4a5b-4c6d-8e7f-0a1b2c3d4e5f"])
def test_rejects_garbage_and_unknown_ids(value):
    probe = _Probe(data={"user": value})

    assert not probe.is_valid()
    assert "user" in probe.errors
