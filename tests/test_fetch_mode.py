"""The suite runs in FETCH_RAISE by default (see the autouse ``fetch_raise`` fixture in conftest.py)."""

import pytest
from django.core.exceptions import FieldFetchBlocked

from apps.accounts.tests.factories import UserFactory
from apps.media.models import Media


def test_lazy_related_load_raises_by_default(db):
    user = UserFactory()
    Media.objects.create(file_name="a.png", owner=user)
    media = Media.objects.get(file_name="a.png")

    with pytest.raises(FieldFetchBlocked):
        media.owner  # noqa: B018


def test_select_related_still_works(db):
    user = UserFactory()
    Media.objects.create(file_name="a.png", owner=user)

    assert Media.objects.select_related("owner").get(file_name="a.png").owner == user


@pytest.mark.lazy_fetch
def test_marker_opts_out_of_the_default(db):
    user = UserFactory()
    Media.objects.create(file_name="a.png", owner=user)

    assert Media.objects.get(file_name="a.png").owner == user
