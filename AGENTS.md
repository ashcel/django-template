# AGENTS.md — django-template

Shared rules: `~/code/CONVENTIONS.md` (no Docker, no push to main, no applied migrations).

## Purpose
Reusable Django + DRF project template: split settings, JWT/OTP account system, base model/serializer/viewset classes, media upload app.

## Stack & versions
- Python 3.11 (venv in `.venv`), Django 5.2.16, DRF 3.17.1, SimpleJWT 5.5.1, django-filter, django-cors-headers
- django-tailwind 4.5.0 (app `theme`), Pillow, whitenoise, gunicorn
- DB: SQLite (`db.sqlite3`) in development; PostgreSQL (psycopg2) in production
- Tests: pytest 9.1 + pytest-django + factory-boy; lint: black/isort/flake8 (line length 120)

## Layout
- `config/` — `settings/{base,development,production}.py`, `urls.py`, `models.py` (`BaseModel`, `CustomImageField`), `middleware.py`, `exceptions.py`
- `apps/accounts/` — Account model, OTP logic, tasks
- `apps/api/` — `base_api.py`, `base_rest.py` (BaseREST/ReadOnlyREST/FormBasedREST), `authentication.py`, `permissions.py`; `v1/{apis,serializers,urls.py}`
- `apps/media/` — upload models + validators; `apps/theme/` — Tailwind app (static/templates empty until `make tailwind-install`)
- `conftest.py` (root) — shared fixtures: `api_client`, `user`, `auth_client`
- `docs/` — adding-a-new-app, extending-the-template; `bin/` — git hook scripts

## Commands (from Makefile; `make help` lists all)
- Run: `make run` · Check: `make check` · Tests: `make test` (`make test-cov`)
- Lint/format: `make lint`, `make format-check`, `make format`
- Install deps: `make install` (inside `.venv`) · Tailwind: `make tailwind-install|start|build`
- Env var names: see `.env.example` (DJANGO_ENV, SECRET_KEY, DB_*, EMAIL_*, ALLOWED_HOSTS, CORS_ALLOWED_ORIGINS, OTP_EXPIRY_MINUTES, AWS_*, SENTRY_*). Never commit `.env`.

## Deploy
- No systemd unit or dev-deploy host exists yet for this project (none discovered).
- Prod entrypoint: gunicorn on `config.wsgi`/`config.asgi`, static via whitenoise (`make collectstatic`). If serving on dev: systemd unit `django-template-web.service` + `dev-deploy django-template proxy <port>`.

## Gotchas
- `manage.py` defaults to `config.settings`, which picks dev/prod via `DJANGO_ENV` (default development). The Makefile and pytest instead pin `config.settings.development`.
- pytest uses `--reuse-db`; after model changes, pass `--create-db` if tests see a stale schema.
- Applying DB migrations (`make migrate`) needs Dee's explicit confirmation; `makemigrations` is fine.
- `compose.yaml`, `docker/`, `.devcontainer/`, `make docker-*` are template leftovers — Docker is banned here; do not use.
- Optional S3 (django-storages) and Sentry deps are commented out in `requirements.txt`; prod settings activate them only when env vars are set.
- `bin/pre-push.sh` runs check + migration-drift + tests (install via `bin/install-hooks.sh`).
- Migrations dirs are excluded from black/isort/flake8.

## Verification checklist
1. `make check` 2. `make test` 3. `make lint` and `make format-check` 4. `makemigrations --check --dry-run` shows no drift (or a new migration file is generated, not applied).
