# AGENTS.md — django-template

Shared rules: `~/code/CONVENTIONS.md` (no Docker, no push to main, no applied migrations).

## Purpose
Reusable Django + DRF project template: split settings, JWT/OTP account system, base model/serializer/viewset classes, media upload app.

## Stack & versions
- Python 3.13 (`.python-version`; `requires-python >=3.12`), Django 6.1.x, DRF 3.18, SimpleJWT 5.5.1, django-filter, django-cors-headers; managed with uv (`pyproject.toml` + `uv.lock`, venv in `.venv`)
- Pillow, whitenoise, gunicorn
- DB: SQLite (`db.sqlite3`) in development; PostgreSQL (psycopg 3) in production
- Tests: pytest + pytest-django + factory-boy; lint/format: ruff (line length 120); types: mypy + django-stubs

## Layout
- `config/` — `settings/{base,development,production}.py`, `urls.py`, `models.py` (`BaseModel`, `CustomImageField`), `middleware.py`, `exceptions.py`
- `apps/accounts/` — Account model, OTP logic, tasks
- `apps/api/` — `base_api.py`, `base_rest.py` (BaseREST/ReadOnlyREST/FormBasedREST), `authentication.py`, `permissions.py`; `v1/{apis,serializers,urls.py}`
- `apps/media/` — upload models + validators
- `conftest.py` (root) — shared fixtures: `api_client`, `user`, `auth_client`
- `docs/` — adding-a-new-app, extending-the-template; design docs in `docs/design/` (SPEC.md, OVERRIDES.md — OVERRIDES wins)

## Commands (from Makefile; `make help` lists all)
- Run: `make run` · Check: `make check` · Tests: `make test` · Typecheck: `make typecheck`
- Lint: `make lint` · Format: `make fmt` · Everything: `make ci`
- Install deps: `make install` (`uv sync --frozen`); add deps with `uv add`
- Env var names: see `.env.example` (DJANGO_ENV, SECRET_KEY, DB_*, EMAIL_*, ALLOWED_HOSTS, CORS_ALLOWED_ORIGINS, OTP_EXPIRY_MINUTES, AWS_*, SENTRY_*). Never commit `.env`.

## Deploy
- No systemd unit or dev-deploy host exists yet for this project (none discovered).
- Prod entrypoint: gunicorn on `config.wsgi`/`config.asgi`, static via whitenoise (`make collectstatic`). If serving on dev: systemd unit `django-template-web.service` + `dev-deploy django-template proxy <port>`.

## Gotchas
- `manage.py` defaults to `config.settings`, which picks dev/prod via `DJANGO_ENV` (default development). The Makefile and pytest instead pin `config.settings.development`.
- pytest uses `--reuse-db`; after model changes, pass `--create-db` if tests see a stale schema.
- Applying DB migrations needs Dee's explicit confirmation (no make target for it); `makemigrations` is fine.
- Docker is banned to RUN on this server; production Docker artifacts arrive in a later milestone (see OVERRIDES.md) and are validated statically only.
- Optional S3 (django-storages) and Sentry deps are not installed; prod settings activate them only when env vars are set.
- Hooks: `uv run pre-commit install` (ruff + mypy + file hygiene).
- Migrations dirs are excluded from ruff; `apps.api`, `apps.media`, `config.forms|models` have mypy `ignore_errors` and some ruff per-file ignores because M3 rewrites them.
- The settings layout (`DJANGO_ENV` switch) is still pre-M2; M2 moves to `config.settings.{local,test,production}`.

## Verification checklist
1. `make check` 2. `make test` 3. `make lint` and `make typecheck` 4. `makemigrations --check --dry-run` shows no drift (or a new migration file is generated, not applied).
