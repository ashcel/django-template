# AGENTS.md — django-template

Shared rules: `~/code/CONVENTIONS.md` (no Docker, no push to main, no applied migrations).

## Purpose
Reusable Django + DRF project template: split settings, JWT/OTP account system, base model/serializer/viewset classes, media upload app.

## Stack & versions
- Python 3.13 (`.python-version`; `requires-python >=3.12`), Django 6.1.x, DRF 3.18, SimpleJWT 5.5.1, django-filter, django-cors-headers; managed with uv (`pyproject.toml` + `uv.lock`, venv in `.venv`)
- Pillow, whitenoise, gunicorn
- Config: django-environ; PostgreSQL 16 (psycopg 3, native pool) everywhere via `DATABASE_URL` (local default `postgres:///django_template_dev`, peer auth); `CACHE_URL`; `MAILER_URL` → Django 6 `MAILERS`; built-in `django.tasks` and CSP; structlog + django-structlog; sentry-sdk 3 (inert without `SENTRY_DSN`)
- Tests: pytest + pytest-django + factory-boy; lint/format: ruff (line length 120); types: mypy + django-stubs

## Layout
- `config/` — `settings/{base,local,test,production}.py` + `settings/components/` (env, database, cache, mail, tasks, security, logging, sentry), `urls.py`, `models.py` (`BaseModel`, `CustomImageField`), `exceptions.py`
- `apps/accounts/` — Account model, OTP logic, tasks
- `apps/api/` — `base_api.py`, `base_rest.py` (BaseREST/ReadOnlyREST/FormBasedREST), `authentication.py`, `permissions.py`; `v1/{apis,serializers,urls.py}`
- `apps/media/` — upload models + validators
- `conftest.py` (root) — shared fixtures: `api_client`, `user`, `auth_client`, `fetch_raise` (opt-in FETCH_RAISE)
- `tests/` — project-level tests (`test_settings.py`: settings contract, run in subprocesses)
- `docs/` — adding-a-new-app, extending-the-template; design docs in `docs/design/` (SPEC.md, OVERRIDES.md — OVERRIDES wins)

## Commands (from Makefile; `make help` lists all)
- Run: `make run` · Check: `make check` · Tests: `make test` · Typecheck: `make typecheck`
- Lint: `make lint` · Format: `make fmt` · Everything: `make ci`
- Install deps: `make install` (`uv sync --frozen`); add deps with `uv add`
- Env var names: see `.env.example` (SECRET_KEY, ALLOWED_HOSTS, DATABASE_URL, CACHE_URL, MAILER_URL, CORS_ALLOWED_ORIGINS, CSRF_TRUSTED_ORIGINS, OTP_EXPIRY_MINUTES, AWS_*, SENTRY_*). Never commit `.env`.

## Deploy
- No systemd unit or dev-deploy host exists yet for this project (none discovered).
- Prod entrypoint: gunicorn on `config.wsgi`/`config.asgi`, static via whitenoise (`make collectstatic`). If serving on dev: systemd unit `django-template-web.service` + `dev-deploy django-template proxy <port>`.

## Gotchas
- One selector, `DJANGO_SETTINGS_MODULE`: `manage.py` → `config.settings.local`, pytest → `config.settings.test`, wsgi/asgi → `config.settings.production`. There is no `DJANGO_ENV`.
- Production requires `SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL` (no defaults). `tests/test_settings.py` runs settings in subprocesses with `ENV_FILE=/dev/null` so a developer `.env` cannot leak in.
- `check --deploy --fail-level WARNING` needs a `SECRET_KEY` of 50+ chars (`SECRET_KEY=x` trips security.W009).
- Tests need the local Postgres (`DATABASE_URL`, default `postgres:///django_template_dev`); pytest creates/drops its own `test_*` database.
- `fetch_raise` is opt-in until M3 removes the legacy lazy `request.user.account` load.
- sentry-sdk 3 has no `[django]` extra and no `send_default_pii`; django-environ ships no type stubs (`environ.*` is in the mypy missing-imports list).
- pytest uses `--reuse-db`; after model changes, pass `--create-db` if tests see a stale schema.
- Applying DB migrations needs Dee's explicit confirmation (no make target for it); `makemigrations` is fine.
- Docker is banned to RUN on this server; production Docker artifacts arrive in a later milestone (see OVERRIDES.md) and are validated statically only.
- Optional S3 (django-storages) and Sentry deps are not installed; prod settings activate them only when env vars are set.
- Hooks: `uv run pre-commit install` (ruff + mypy + file hygiene).
- Migrations dirs are excluded from ruff; `apps.api`, `apps.media`, `config.forms|models` have mypy `ignore_errors` and some ruff per-file ignores because M3 rewrites them. `config/settings/*.py` keep F403/F405 (star imports of `base` are the layout).

## Verification checklist
1. `make check` 2. `make test` 3. `make lint` and `make typecheck` 4. `makemigrations --check --dry-run` shows no drift (or a new migration file is generated, not applied).
5. Prod settings: `DJANGO_SETTINGS_MODULE=config.settings.production SECRET_KEY=<50+ chars> ALLOWED_HOSTS=example.com DATABASE_URL=postgres://u:p@localhost/db CSRF_TRUSTED_ORIGINS=https://example.com uv run python manage.py check --deploy --fail-level WARNING`
