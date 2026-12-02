# Django 6.1 notes

What the template relies on, for anyone porting a project from 5.x.

- **Version pins**: Django `>=6.1.3,<6.2`, Python 3.13 (`requires-python >=3.12`). Check
  `uv run python -W error::DeprecationWarning manage.py check` when bumping.
- **Tasks**: built-in `django.tasks` (`@task`, `.enqueue()`), configured in `config/settings/components/tasks.py`.
  Local/test use `ImmediateBackend`, production `DummyBackend` (no worker ships). Replace the `django_tasks` backport
  imports if you carry any. Enqueue on commit: `transaction.on_commit(lambda: task.enqueue(...))`.
- **CSP**: `ContentSecurityPolicyMiddleware` and `SECURE_CSP` (`components/security.py`) replace django-csp.
- **Mail**: the `MAILERS` setting, built from `MAILER_URL` (`components/mail.py`), replaces `EMAIL_BACKEND`/`EMAIL_*`.
- **Fetch modes**: `FETCH_RAISE` turns lazy related loads into errors. 6.1 has no setting for the default,
  so `conftest.py` patches `django.db.models.query.DEFAULT_FETCH_MODE` in an autouse fixture.
- **Database**: PostgreSQL 15+ (psycopg 3, native connection pool); no SQLite path.
- **Third-party gap**: drf-spectacular's classifiers stop at Django 6.0 but schema generation, validation and the
  test suite pass on 6.1.
