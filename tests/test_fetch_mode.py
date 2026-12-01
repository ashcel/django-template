import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import FieldFetchBlocked

from apps.api.methods import create_account


def test_lazy_related_load_is_allowed_by_default(db):
    create_account(username="a@example.com", password="Purple!Falcon42Nest")
    user = get_user_model().objects.get(username="a@example.com")
    assert user.account.pk


def test_fetch_raise_blocks_lazy_related_load(db, fetch_raise):
    create_account(username="b@example.com", password="Purple!Falcon42Nest")
    user = get_user_model().objects.get(username="b@example.com")
    with pytest.raises(FieldFetchBlocked):
        user.account  # noqa: B018
