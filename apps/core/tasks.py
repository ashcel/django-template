"""Helpers for ``django.tasks``.

Django's task framework has no retry policy of its own, and the template ships no worker, so
retries are plain re-enqueues. That works unchanged on every backend, including whichever real
queue a project adds later.
"""

import functools
import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from django.tasks import TaskContext
from django.utils import timezone

logger = logging.getLogger(__name__)

RETRY_KWARG = "_attempt"


def retry_on(
    *exceptions: type[BaseException],
    max_attempts: int = 3,
    base_delay: timedelta = timedelta(seconds=30),
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Re-enqueue a task when it raises one of ``exceptions``, with exponential backoff.

    Apply it under ``@task(takes_context=True)``; the wrapper takes the context as its first argument
    and the wrapped function does not see it::

        @task(takes_context=True)
        @retry_on(ConnectionError, max_attempts=4)
        def push_webhook(url: str) -> None: ...

    The attempt number travels in a hidden keyword argument, because every re-enqueue is a new task
    result and ``context.attempt`` restarts at 1. The delay is ``base_delay * 2 ** (attempt - 1)`` and is
    applied only when the backend supports deferral (``ImmediateBackend`` retries straight away). Once
    ``max_attempts`` is spent, the last exception propagates and the result is marked failed.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    if not exceptions:
        raise ValueError("retry_on needs at least one exception type")

    def decorate(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(context: TaskContext, *args: Any, **kwargs: Any) -> Any:
            attempt = int(kwargs.pop(RETRY_KWARG, 1))
            try:
                return func(*args, **kwargs)
            except exceptions as exc:
                if attempt >= max_attempts:
                    raise
                task = context.task_result.task
                if task.get_backend().supports_defer:
                    task = task.using(run_after=timezone.now() + base_delay * 2 ** (attempt - 1))
                logger.warning(
                    "task_retry",
                    extra={"task": task.name, "attempt": attempt, "max_attempts": max_attempts, "error": repr(exc)},
                )
                task.enqueue(*args, **{**kwargs, RETRY_KWARG: attempt + 1})
                return None

        # Hide the wrapped function from inspect.signature: django.tasks checks that the task's first
        # parameter is ``context``, and the wrapper is the one that takes it.
        del wrapper.__wrapped__
        return wrapper

    return decorate
