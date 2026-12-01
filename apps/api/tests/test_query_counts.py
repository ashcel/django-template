"""Every list endpoint has a fixed query budget, independent of how many rows it returns.

The budget is asserted twice: an absolute ceiling (``django_assert_max_num_queries``) and equality
between a small and a large page, so an N+1 shows up even if the ceiling is generous.
"""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.accounts.tests.factories import UserFactory
from apps.media.models import Media

pytestmark = [pytest.mark.django_db, pytest.mark.urls("apps.api.tests.urls")]

# (url, auth required, ceiling). Anonymous: count + page. Authenticated adds the user lookup and
# the throttled last-seen touch.
ENDPOINTS = [
    ("/catalogue/", False, 3),
    ("/mine/", True, 5),
    ("/shared/", True, 5),
]


def make_rows(owner, count):
    others = [UserFactory() for _ in range(count)]
    Media.objects.bulk_create([Media(file_name=f"{i}.png", owner=owner if i % 2 else others[i]) for i in range(count)])


def queries_for(client, url):
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(url)
    assert response.status_code == 200
    assert response.data["results"], "the endpoint must return rows for the budget to mean anything"
    return len(ctx)


@pytest.mark.parametrize(("url", "authenticated", "ceiling"), ENDPOINTS)
def test_list_query_count_is_bounded(request, user, url, authenticated, ceiling, django_assert_max_num_queries):
    client = request.getfixturevalue("auth_client" if authenticated else "api_client")
    make_rows(user, 4)
    client.get(url)

    with django_assert_max_num_queries(ceiling):
        client.get(url)


@pytest.mark.parametrize(("url", "authenticated", "ceiling"), ENDPOINTS)
def test_list_query_count_does_not_grow_with_rows(request, user, url, authenticated, ceiling):
    client = request.getfixturevalue("auth_client" if authenticated else "api_client")
    make_rows(user, 4)
    client.get(url)  # warm-up: the first authenticated call writes last_seen, later ones are cache-guarded
    small = queries_for(client, url)

    make_rows(user, 16)
    large = queries_for(client, url)

    assert large == small <= ceiling
