"""The suite runs in FETCH_RAISE by default (see the autouse ``fetch_raise`` fixture in conftest.py)."""

import pytest
from django.core.exceptions import FieldFetchBlocked

from apps.accounts.tests.factories import UserFactory
from tests.sample.models import Item


def test_lazy_related_load_raises_by_default(db):
    user = UserFactory()
    Item.objects.create(name="a.png", owner=user)
    media = Item.objects.get(name="a.png")

    with pytest.raises(FieldFetchBlocked):
        media.owner  # noqa: B018


def test_select_related_still_works(db):
    user = UserFactory()
    Item.objects.create(name="a.png", owner=user)

    assert Item.objects.select_related("owner").get(name="a.png").owner == user


@pytest.mark.lazy_fetch
def test_marker_opts_out_of_the_default(db):
    user = UserFactory()
    Item.objects.create(name="a.png", owner=user)

    assert Item.objects.get(name="a.png").owner == user
