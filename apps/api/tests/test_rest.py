import uuid

import pytest

from apps.accounts.tests.factories import UserFactory
from tests.sample.models import Item

pytestmark = [pytest.mark.django_db, pytest.mark.urls("apps.api.tests.urls")]


def test_anonymous_requests_are_rejected_by_default(api_client):
    response = api_client.get("/mine/")

    assert response.status_code == 401
    assert response.data["error"]["code"] == "not_authenticated"


def test_explicit_allow_any_opts_out(api_client):
    response = api_client.get("/catalogue/")

    assert response.status_code == 200
    assert set(response.data) == {"count", "next", "previous", "results"}


def test_create_stamps_the_owner_and_returns_public_id_only(auth_client, user):
    response = auth_client.post("/mine/", {"name": "a.png"})

    assert response.status_code == 201
    assert set(response.data) == {"public_id", "created_at", "updated_at", "name", "owner"}
    assert response.data["owner"] == str(user.public_id)
    assert Item.objects.get(public_id=response.data["public_id"]).owner_id == user.pk


def test_client_cannot_set_read_only_fields(auth_client, user):
    other = UserFactory()
    fixed = str(uuid.uuid4())

    response = auth_client.post("/mine/", {"name": "a.png", "public_id": fixed, "owner": str(other.public_id)})

    assert response.status_code == 201
    assert response.data["public_id"] != fixed
    assert response.data["owner"] == str(user.public_id)


def test_retrieve_update_and_delete_by_public_id(auth_client, user):
    media = Item.objects.create(name="a.png", owner=user)
    url = f"/mine/{media.public_id}/"

    assert auth_client.get(url).data["public_id"] == str(media.public_id)
    assert auth_client.patch(url, {"name": "b.png"}).data["name"] == "b.png"
    assert auth_client.delete(url).status_code == 204
    assert not Item.objects.filter(pk=media.pk).exists()


def test_integer_pk_is_not_an_address(auth_client, user):
    media = Item.objects.create(name="a.png", owner=user)

    assert auth_client.get(f"/mine/{media.pk}/").status_code == 404


@pytest.mark.parametrize("lookup", ["not-a-uuid", "00000000-0000-0000-0000-000000000000"])
def test_missing_and_malformed_ids_are_the_same_404(auth_client, lookup):
    response = auth_client.get(f"/mine/{lookup}/")

    assert response.status_code == 404
    assert response.data["error"]["code"] == "not_found"


def test_rows_of_other_users_are_invisible(auth_client):
    theirs = Item.objects.create(name="x.png", owner=UserFactory())

    assert auth_client.get(f"/mine/{theirs.public_id}/").status_code == 404
    assert auth_client.get("/mine/").data["count"] == 0


def test_invalid_input_uses_the_validation_envelope(auth_client):
    response = auth_client.post("/mine/", {"name": "x" * 601})

    assert response.status_code == 400
    assert response.data["error"]["code"] == "validation_error"
    assert "name" in response.data["error"]["fields"]


def test_read_only_viewset_has_no_write_routes(auth_client):
    media = Item.objects.create(name="a.png")

    assert auth_client.post("/catalogue/", {"name": "n"}).status_code == 405
    assert auth_client.put(f"/catalogue/{media.public_id}/", {"name": "n"}).status_code == 405
    assert auth_client.delete(f"/catalogue/{media.public_id}/").status_code == 405
    assert auth_client.get(f"/catalogue/{media.public_id}/").status_code == 200


def test_misconfigured_viewset_fails_loudly(auth_client):
    with pytest.raises(NotImplementedError, match="model"):
        auth_client.get("/bare/")


def test_owner_or_read_only(auth_client, user):
    mine = Item.objects.create(name="m.png", owner=user)
    theirs = Item.objects.create(name="t.png", owner=UserFactory())

    assert auth_client.get(f"/shared/{theirs.public_id}/").status_code == 200
    assert auth_client.patch(f"/shared/{theirs.public_id}/", {"name": "z"}).status_code == 403
    assert auth_client.patch(f"/shared/{mine.public_id}/", {"name": "z"}).status_code == 200


def test_permission_denied_uses_the_envelope(auth_client):
    theirs = Item.objects.create(name="t.png", owner=UserFactory())

    response = auth_client.delete(f"/shared/{theirs.public_id}/")

    assert response.status_code == 403
    assert response.data["error"]["code"] == "permission_denied"


def test_list_does_not_run_per_row_queries(auth_client, user, django_assert_max_num_queries):
    Item.objects.bulk_create([Item(name=f"{n}.png", owner=user) for n in range(15)])

    # one for the user (JWT), one count, one page; FETCH_RAISE would error on any lazy owner load.
    with django_assert_max_num_queries(5):
        response = auth_client.get("/mine/")

    assert response.data["count"] == 15
