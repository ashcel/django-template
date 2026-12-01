"""Shared fixtures for the whole test suite.

Kept at the repo root (rather than inside an app) so every test under ``apps/`` and ``tests/`` gets
these without an import.
"""

import pytest
from django.core.cache import cache
from django.db.models import FETCH_RAISE, query
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.api.authentication import token_pair_for_user


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "lazy_fetch: allow lazy related loads (disables the FETCH_RAISE default)")


@pytest.fixture(autouse=True)
def fetch_raise(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Make accidental lazy loads (N+1 queries) raise instead of silently querying.

    Django 6.1 has no setting for the default fetch mode, only this module constant, so this is an
    autouse fixture. Opt a test out with ``@pytest.mark.lazy_fetch``.
    """
    if request.node.get_closest_marker("lazy_fetch"):
        return
    monkeypatch.setattr(query, "DEFAULT_FETCH_MODE", FETCH_RAISE)


@pytest.fixture(autouse=True)
def clear_cache() -> None:
    """Throttle counters and the last-seen guard live in the cache; start every test clean."""
    cache.clear()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user(db: None) -> User:
    return UserFactory(email="jane@example.com")


@pytest.fixture
def auth_client(user: User) -> APIClient:
    """APIClient carrying a valid ``Authorization: Bearer <access>`` header."""
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token_pair_for_user(user)['access']}")
    return client
