"""Django 6 built-in ``django.tasks`` backends.

No production worker ships with the template. Local and test run tasks inline
(``ImmediateBackend``); production defaults to ``DummyBackend``, which only records
enqueued tasks. Point ``TASKS`` at a real backend (a worker process reading a queue)
when a project needs one; call sites keep using ``@task`` and ``.enqueue()``.
"""

IMMEDIATE = {"default": {"BACKEND": "django.tasks.backends.immediate.ImmediateBackend"}}
DUMMY = {"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}}
