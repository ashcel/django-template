import pytest
from django.tasks import task

from apps.core.tasks import retry_on

CALLS: list[int] = []


@task(takes_context=True)
@retry_on(ConnectionError, max_attempts=3)
def flaky(fail_times: int, label: str = "x") -> str:
    CALLS.append(len(CALLS) + 1)
    if len(CALLS) <= fail_times:
        raise ConnectionError("down")
    return label


@task(takes_context=True)
@retry_on(ConnectionError, max_attempts=3)
def wrong_error() -> None:
    CALLS.append(1)
    raise ValueError("not retryable")


@task(takes_context=True)
@retry_on(ConnectionError, max_attempts=1)
def once() -> None:
    raise ConnectionError("down")


@pytest.fixture(autouse=True)
def _reset_calls() -> None:
    CALLS.clear()


def test_succeeds_first_time_without_retry() -> None:
    result = flaky.enqueue(0, label="ok")
    assert result.return_value == "ok"
    assert len(CALLS) == 1


def test_retries_until_it_succeeds() -> None:
    flaky.enqueue(2)
    assert len(CALLS) == 3


def test_stops_enqueuing_after_max_attempts() -> None:
    # Immediate runs each retry inline: 3 calls in total, and the last one's exception ends the chain.
    flaky.enqueue(10)
    assert len(CALLS) == 3


def test_last_attempt_propagates_the_exception() -> None:
    result = once.enqueue()
    assert result.status.name == "FAILED"
    assert "ConnectionError" in result.errors[0].exception_class_path


def test_other_exceptions_are_not_retried() -> None:
    result = wrong_error.enqueue()
    assert result.status.name == "FAILED"
    assert CALLS == [1]


def test_backoff_is_applied_when_backend_supports_defer(monkeypatch: pytest.MonkeyPatch) -> None:
    from django.tasks.backends.immediate import ImmediateBackend

    monkeypatch.setattr(ImmediateBackend, "supports_defer", True, raising=False)
    seen: list[object] = []
    real_using = type(flaky).using

    def spy(self, **kw):
        seen.append(kw.get("run_after"))
        return real_using(self, **kw)

    monkeypatch.setattr(type(flaky), "using", spy)
    flaky.enqueue(1)
    assert len(seen) == 1 and seen[0] is not None


def test_rejects_bad_configuration() -> None:
    with pytest.raises(ValueError):
        retry_on(ConnectionError, max_attempts=0)
    with pytest.raises(ValueError):
        retry_on()
