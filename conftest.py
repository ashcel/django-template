"""Shared fixtures for the whole test suite.

Kept at the repo root (rather than inside an app) so every test under
``apps/`` gets these for free without an import.
"""

import pytest
from rest_framework.test import APIClient

from apps.api.authentication import token_pair_for_user
from apps.api.methods import create_account

# Long/uncommon enough to clear Django's default AUTH_PASSWORD_VALIDATORS.
TEST_PASSWORD = "Purple!Falcon42Nest"


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user(db):
    """A user whose signup OTP has already been confirmed."""
    actor = create_account(username="jane@example.com", password=TEST_PASSWORD)
    actor.account.setup_complete = True
    actor.account.save(update_fields=["setup_complete"])
    return actor


@pytest.fixture
def auth_client(user):
    """APIClient carrying a valid ``Authorization: Bearer <access>`` header."""
    client = APIClient()
    tokens = token_pair_for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client
