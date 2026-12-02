import pytest
from django.test import Client

from apps.health import checks


@pytest.fixture
def client() -> Client:
    return Client()


def test_healthz_is_ok_without_touching_the_database(client: Client) -> None:
    # No django_db mark: pytest-django raises if the view opens a connection.
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "no-cache" in response["Cache-Control"]


def test_healthz_accepts_head_and_rejects_post(client: Client) -> None:
    assert client.head("/healthz").status_code == 200
    assert client.post("/healthz").status_code == 405


@pytest.mark.django_db
def test_readyz_ok(client: Client) -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "checks": {"database": "ok", "cache": "ok", "migrations": "ok"},
    }


@pytest.mark.django_db
@pytest.mark.parametrize("name", ["database", "cache", "migrations"])
def test_readyz_503_when_one_check_fails(client: Client, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    def boom() -> None:
        raise RuntimeError("secret internals: password=hunter2")

    monkeypatch.setitem(checks.CHECKS, name, boom)
    response = client.get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"][name] == "fail"
    assert [k for k, v in body["checks"].items() if v == "ok"] == [k for k in checks.CHECKS if k != name]
    assert "hunter2" not in response.content.decode()


@pytest.mark.django_db
def test_check_cache_fails_when_round_trip_breaks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checks.cache, "get", lambda key: None)
    with pytest.raises(RuntimeError, match="cache"):
        checks.check_cache()


@pytest.mark.django_db
def test_check_migrations_fails_when_plan_is_not_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checks.MigrationExecutor, "migration_plan", lambda self, targets: [("x", False)])
    with pytest.raises(RuntimeError, match="unapplied"):
        checks.check_migrations()
