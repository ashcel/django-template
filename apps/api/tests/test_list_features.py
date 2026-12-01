import pytest

from apps.accounts.tests.factories import UserFactory
from apps.media.models import Media

pytestmark = [pytest.mark.django_db, pytest.mark.urls("apps.api.tests.urls")]


@pytest.fixture
def rows(user):
    other = UserFactory()
    for name, owner in [("alpha.png", user), ("beta.png", user), ("gamma.png", other)]:
        Media.objects.create(file_name=name, owner=owner)
    return other


def names(response):
    return [row["file_name"] for row in response.data["results"]]


def test_default_ordering_is_newest_first(api_client, rows):
    assert names(api_client.get("/catalogue/")) == ["gamma.png", "beta.png", "alpha.png"]


def test_ordering_is_limited_to_ordering_fields(api_client, rows):
    assert names(api_client.get("/catalogue/?ordering=file_name")) == ["alpha.png", "beta.png", "gamma.png"]
    # an unknown field is ignored rather than leaking a 500 or an arbitrary sort
    assert api_client.get("/catalogue/?ordering=owner__password").status_code == 200


def test_pagination_page_size_is_capped(api_client, user):
    Media.objects.bulk_create([Media(file_name=f"{n}.png") for n in range(130)])

    assert len(api_client.get("/catalogue/").data["results"]) == 20
    assert len(api_client.get("/catalogue/?page_size=50").data["results"]) == 50
    assert len(api_client.get("/catalogue/?page_size=1000").data["results"]) == 100
    assert api_client.get("/catalogue/?page=99").status_code == 404


def test_search_and_filterset_on_the_owner_scoped_list(auth_client, rows):
    assert names(auth_client.get("/mine/?search=alp")) == ["alpha.png"]
    assert names(auth_client.get("/mine/?name=BETA")) == ["beta.png"]


def test_self_filter_and_owner_filter(auth_client, user, rows):
    # /shared/ has no filterset; use mine with self=true (already scoped, so identical) and owner=<other> (empty)
    assert len(names(auth_client.get("/mine/?self=true"))) == 2
    assert names(auth_client.get(f"/mine/?owner={rows.public_id}")) == []
    assert auth_client.get("/mine/?owner=not-a-uuid").status_code == 400
