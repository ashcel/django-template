import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.core.exceptions import BusinessRuleError
from apps.notes import selectors, services
from apps.notes.models import Note
from apps.notes.tests.factories import NoteFactory

pytestmark = pytest.mark.django_db


def test_selector_returns_only_the_owners_notes(user):
    mine = NoteFactory(owner=user)
    NoteFactory(owner=UserFactory())

    assert list(selectors.notes_for(user)) == [mine]


def test_archive_sets_the_timestamp_once(user):
    note = NoteFactory(owner=user)

    services.archive_note(note)
    assert note.archived_at is not None

    with pytest.raises(BusinessRuleError) as exc:
        services.archive_note(note)
    assert exc.value.code == "already_archived"


def test_create_stamps_owner_and_hides_the_pk(auth_client, user):
    response = auth_client.post("/api/v1/notes/", {"title": "Hello", "body": "World"})

    assert response.status_code == 201
    assert response.data["owner"] == str(user.public_id)
    assert Note.objects.get(public_id=response.data["public_id"]).owner_id == user.pk
    assert "id" not in response.data


def test_title_is_required(auth_client):
    response = auth_client.post("/api/v1/notes/", {"body": "x"})

    assert response.status_code == 400
    assert "title" in response.data["error"]["fields"]


def test_list_is_scoped_filtered_and_searchable(auth_client, user):
    NoteFactory(owner=user, title="Groceries")
    NoteFactory(owner=user, title="Taxes", archived_at=timezone.now())
    NoteFactory(owner=UserFactory(), title="Groceries")

    everything = auth_client.get("/api/v1/notes/")
    archived = auth_client.get("/api/v1/notes/", {"archived": "true"})
    found = auth_client.get("/api/v1/notes/", {"search": "grocer"})

    assert everything.data["count"] == 2
    assert [n["title"] for n in archived.data["results"]] == ["Taxes"]
    assert [n["title"] for n in found.data["results"]] == ["Groceries"]


def test_someone_elses_note_is_a_404(auth_client):
    other = NoteFactory(owner=UserFactory())

    response = auth_client.get(f"/api/v1/notes/{other.public_id}/")

    assert response.status_code == 404


def test_archive_endpoint_and_the_conflict_on_repeat(auth_client, user):
    note = NoteFactory(owner=user)
    url = f"/api/v1/notes/{note.public_id}/archive/"

    first = auth_client.post(url)
    second = auth_client.post(url)

    assert first.status_code == 200
    assert first.data["archived_at"] is not None
    assert second.status_code == 422
    assert second.data["error"]["code"] == "already_archived"


def test_anonymous_is_rejected(api_client):
    assert api_client.get("/api/v1/notes/").status_code == 401


def test_list_query_count_does_not_grow_with_rows(auth_client, user):
    def queries() -> int:
        with CaptureQueriesContext(connection) as ctx:
            response = auth_client.get("/api/v1/notes/")
        assert response.status_code == 200
        return len(ctx)

    Note.objects.bulk_create([Note(title=f"n{i}", owner=user) for i in range(4)])
    auth_client.get("/api/v1/notes/")  # warm-up: the first call writes last_seen
    small = queries()

    Note.objects.bulk_create([Note(title=f"m{i}", owner=user) for i in range(16)])

    assert queries() == small <= 5
