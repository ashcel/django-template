# AGENTS.md — django-template

Shared rules: `~/code/CONVENTIONS.md` (no Docker, no push to main, no applied migrations).

## Purpose
Reusable Django + DRF project template: split settings, JWT/OTP account system, base model/serializer/viewset classes, optional notifications and files modules.

## Stack & versions
- Python 3.13 (`.python-version`; `requires-python >=3.12`), Django 6.1.x, DRF 3.18, SimpleJWT 5.5.1, drf-spectacular 0.30 (works on 6.1, classifiers stop at 6.0), django-filter, django-cors-headers; managed with uv (`pyproject.toml` + `uv.lock`, venv in `.venv`)
- Pillow, whitenoise, gunicorn
- Config: django-environ; PostgreSQL 16 (psycopg 3, native pool) everywhere via `DATABASE_URL` (local default `postgres:///django_template_dev`, peer auth); `CACHE_URL`; `MAILER_URL` → Django 6 `MAILERS`; built-in `django.tasks` and CSP; structlog + django-structlog; sentry-sdk 3 (inert without `SENTRY_DSN`)
- Tests: pytest + pytest-django + pytest-xdist + pytest-cov + factory-boy (branch coverage gate 85%, subprocess-measured); lint/format: ruff (line length 120); types: mypy + django-stubs

## Layout
- `config/` — `settings/{base,local,test,production}.py` + `settings/components/` (env, database, cache, mail, rest, tasks, security, logging, sentry), `urls.py`
- `apps/core/` — no tables: `models.py` (`TimeStampedModel`, `PublicIdModel`, `BaseModel`, `OwnedModel`), `exceptions.py` (domain errors + DRF handler = the error envelope), `serializers.py` (`PublicIdRelatedField`, `BaseModelSerializer`), `redaction.py`
- `apps/accounts/` — custom email-login `User` (`AUTH_USER_MODEL`), `services.py` (`touch_last_seen`, OTP issue/consume, register/verify/login/reset flows), `OneTimeCode` (HMAC-hashed codes, attempt lock), `tasks.py` (`send_code_email` on `django.tasks`, enqueued on commit), `views.py`/`urls.py` (`/api/v1/auth/*`, `/api/v1/me/`)
- `apps/api/` — `base_rest.py` (BaseREST/ReadOnlyREST, lookup by `public_id`), `authentication.py`, `permissions.py`, `filters.py`, `pagination.py`, `schema.py` (spectacular extensions), `urls.py` (`/api/schema/`, `/api/docs/`), `v1/urls.py`; `tests/urls.py` is a throwaway URLconf over `tests.sample.Item`
- `apps/health/` — `/healthz` (liveness), `/readyz` (db/cache/migrations checks, 503 on failure); plain Django views, outside DRF
- `apps/media/` — OPTIONAL files module (off by default): `Media`/`Image`, validators, `methods.py` (sniffing, thumbnails), `services`/`selectors`, `MediaAPI` at `/api/v1/media/`
- `apps/notifications/` — OPTIONAL: `EmailLog`, `services.send_email` (log + enqueue on commit), `tasks.deliver_email` (retries, marks `failed`)
- `apps/notes/` — example resource (model, `selectors.py`, `services.py`, `BaseREST` view, filter, factory, tests); registered in `apps/api/v1/urls.py`; marked for deletion per `docs/example-notes.md`
- `conftest.py` (root) — shared fixtures: `api_client`, `user`, `auth_client`, autouse `fetch_raise` (FETCH_RAISE; opt out with `@pytest.mark.lazy_fetch`); users come from `apps.accounts.tests.factories.UserFactory`
- `tests/` — project-level tests (`test_settings.py`: settings contract, run in subprocesses); `tests/sample/` is a test-only app (`Item`, a BaseModel + OwnedModel) installed by `config.settings.test` only, so shared api/core tests never depend on an optional module
- `.github/` — `workflows/ci.yml` (lint, typecheck, secrets, test+coverage on Postgres 16, checks, docker build-only) and `dependabot.yml` (uv, actions, docker); validate with `uvx check-jsonschema --builtin-schema vendor.github-workflows .github/workflows/ci.yml` (no `act`: needs Docker)
- `deploy/` — `gunicorn.conf.py` (env-driven, shared by systemd and the image), `systemd/` units + cleanup timer, `deploy.sh` (`make deploy`), `healthcheck.py`
- `Dockerfile`, `compose.yaml`, `.dockerignore` — production container artifacts, validated statically only (never build/run here)
- `copier.yml` + `.copier/stamp.py` + `{{ _copier_conf.answers_file }}.jinja` — stamping new projects (`uvx copier copy --trust <abs path> <dest>`); the task renames `django-template`/`django_template` and drops `apps/notes` unless `keep_notes`; `docs/design/` and `copier.yml` are not copied
- `docs/` — optional-modules, new-project, adding-a-new-app, api-conventions, example-notes, extending-the-template, upgrading-to-django-6, recipe-stripe-webhooks, recipe-channels (recipes only, nothing in-tree), deploy-systemd, deploy-docker; design docs in `docs/design/` (SPEC.md, OVERRIDES.md — OVERRIDES wins)

## Commands (from Makefile; `make help` lists all)
- Run: `make run` · Check: `make check` · Tests: `make test` · Coverage gate: `make cov` · Typecheck: `make typecheck`
- Lint: `make lint` · Format: `make fmt` · Everything: `make ci`
- Install deps: `make install` (`uv sync --frozen`); add deps with `uv add`
- Env var names: see `.env.example` (SECRET_KEY, ALLOWED_HOSTS, DATABASE_URL, CACHE_URL, MAILER_URL, CORS_ALLOWED_ORIGINS, CSRF_TRUSTED_ORIGINS, OTP_EXPIRY_MINUTES, OTP_MAX_ATTEMPTS, OTP_RESEND_COOLDOWN_SECONDS, ALLOW_UNVERIFIED_LOGIN, THROTTLE_*, NUM_PROXIES, AWS_*, SENTRY_*). Never commit `.env`.

## Deploy
- Dev server: `deploy/systemd/django-template-web.service` (+ cleanup service/timer) behind Caddy; `make deploy` syncs, collectstatics, runs `check --deploy`, refuses while migrations are unapplied, then restarts. Setup: `docs/deploy-systemd.md`, then `dev-deploy django-template proxy 8000`.
- Production: gunicorn via `deploy/gunicorn.conf.py` on `config.wsgi`, static via whitenoise; container path in `docs/deploy-docker.md`. The image never migrates on start.
- Tasks: `django.tasks` Immediate (local/test), Dummy (production, no worker ships). `apps.core.tasks.retry_on` for retries.

## Gotchas
- One selector, `DJANGO_SETTINGS_MODULE`: `manage.py` → `config.settings.local`, pytest → `config.settings.test`, wsgi/asgi → `config.settings.production`. There is no `DJANGO_ENV`.
- Production requires `SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL` (no defaults). `tests/test_settings.py` runs settings in subprocesses with `ENV_FILE=/dev/null` so a developer `.env` cannot leak in.
- `check --deploy --fail-level WARNING` needs a `SECRET_KEY` of 50+ chars (`SECRET_KEY=x` trips security.W009).
- Tests need the local Postgres (`DATABASE_URL`, default `postgres:///django_template_dev`); pytest creates/drops its own `test_*` database.
- Tests run in FETCH_RAISE: serializers/selectors must `select_related`/`prefetch_related` what they read, or the test raises `FieldFetchBlocked`.
- Error envelope `{"error": {code, message, fields?, request_id}}`; services raise `apps.core.exceptions.*`, never build error responses by hand. `DEFAULT_PERMISSION_CLASSES` is `IsAuthenticated`; public views opt out with `AllowAny`.
- `makemigrations --check` must be clean. This is a template, so M3 regenerated the initial migrations (never applied anywhere); once a project applies them, add migrations normally.
- mypy: `apps.core|accounts|api` and `config` require typed defs (tests exempt); `apps.media` and `apps.notifications` are typed too (no `ignore_errors` left). DRF/Django generics are stub-only, so don't subscript them at runtime (`ModelSerializer[X]` crashes).
- `.gitignore` anchors `/media/` (the runtime upload dir); an unanchored `media/` once hid `apps/media` from git and ruff.
- sentry-sdk 3 has no `[django]` extra and no `send_default_pii`; django-environ ships no type stubs (`environ.*` is in the mypy missing-imports list).
- pytest uses `--reuse-db`; after model changes, pass `--create-db` if tests see a stale schema.
- Applying DB migrations needs Dee's explicit confirmation (no make target for it); `makemigrations` is fine.
- Docker is banned to RUN on this server; production Docker artifacts arrive in a later milestone (see OVERRIDES.md) and are validated statically only.
- Optional modules: `OPTIONAL_APPS=apps.notifications,apps.media` in env enables them (`config/settings/base.py`: `KNOWN_OPTIONAL_APPS`; `apps/api/v1/urls.py` mounts URLs of installed ones). `config.settings.test` installs every module that exists, so tests/coverage always include them; deleting a module folder leaves `make ci` green (verified by deleting both). `make schema` checks migrations and the OpenAPI schema under both local (modules off) and test (modules on) settings. Docs: `docs/optional-modules.md`.
- S3 (django-storages) is the `s3` extra (`uv sync --extra s3`); Sentry is core. Prod settings activate S3 only when `AWS_STORAGE_BUCKET_NAME` is set.
- mypy's django plugin reads `config.settings.test`, so the optional modules and `tests.sample` are type-checked.
- Hooks: `uv run pre-commit install` (ruff + mypy + gitleaks + file hygiene). `.gitleaks.toml` allowlists the truncated JWT placeholder in docs.
- Parametrize ids must be deterministic (no `uuid4()` in `parametrize`): xdist workers must collect identical test ids.
- Every list endpoint (the `apps/api/tests/urls.py` ones, plus `/api/v1/notes/` in `apps/notes/tests/test_notes.py`) has a query budget in `apps/api/tests/test_query_counts.py`; add new list endpoints to its `ENDPOINTS`. Warm up an authenticated client first (first call writes `last_seen`).
- Coverage uses `patch = ["subprocess"]` so `tests/test_settings.py` child interpreters count; `tests/test_settings.py::run` forwards `COVERAGE_*` env for that.
- Migrations dirs are excluded from ruff. `config/settings/*.py` keep F403/F405 (star imports of `base` are the layout).

- Auth flows: every public auth view sets `authentication_classes = []` and a `throttle_scope` (`auth_login|auth_otp|auth_reset`, 5/min default). Responses for register/resend/reset are identical whether or not the email exists; wrong/expired/locked/unknown all return `invalid_code`; all login failures return `invalid_credentials`. Tests call `TestCase.captureOnCommitCallbacks(execute=True)` so the email task runs. Test settings raise throttle rates to 100000/min; throttle tests lower one scope via `monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, ...)`.
- Behind Caddy set `NUM_PROXIES=1`, otherwise throttles key on the proxy IP (default 0 = REMOTE_ADDR only, safe against spoofed X-Forwarded-For).
- `apps/api/authentication.py` imports `touch_last_seen` lazily: `accounts.services` imports simplejwt models, which cycle with DRF settings loading.

## Verification checklist
1. `make check` 2. `make cov` (or `make test`) 3. `make lint` and `make typecheck` 4. `makemigrations --check --dry-run` shows no drift (or a new migration file is generated, not applied). 4b. `uv run python manage.py spectacular --validate --fail-on-warn --file $TMPDIR/schema.yml` passes.
5. Prod settings: `DJANGO_SETTINGS_MODULE=config.settings.production SECRET_KEY=<50+ chars> ALLOWED_HOSTS=example.com DATABASE_URL=postgres://u:p@localhost/db CSRF_TRUSTED_ORIGINS=https://example.com uv run python manage.py check --deploy --fail-level WARNING`
- Template renames: any new hard-coded `django-template` / `django_template` string is rewritten by `.copier/stamp.py`, so keep that spelling for project-name occurrences. After changing `copier.yml` or the stamp script, stamp into `$TMPDIR` and run `make ci` there (also with `-d keep_notes=true`).
- The business-name grep from SPEC M7 matches only `docs/design/` (the design docs quote the names they forbid); the stamped project excludes that folder.
