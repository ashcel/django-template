# SPEC — Production-grade Django API template

Status: draft for owner review · Date: 2026-12-01
Inputs audited (read-only):
- **A** = `~/code/work/metaviva` (Django 4.1.7 / Python 3.10, branch `main`, 686 tracked files)
- **B** = `~/code/work/django-template` (Django 5.2.16 / Python 3.11, split settings, SimpleJWT, base REST classes). Note: **B is not a git repository.**

Paths below are relative to A unless prefixed `B:`. The template is referred to as `{{project}}`. No business domain or project names carry over.

---

## 0. TL;DR

- Build the template on **B's skeleton** (`config/` + `apps/`, split settings, DRF-mixin `BaseREST`, SimpleJWT, pytest fixtures). Bring over **A's integration-seam ideas**: one settings module per integration that does nothing when unset, thin vendor client modules, a signed webhook view, a `.delay()`-style task seam, a JSON log formatter, and a `pre-push` gate of lint, migration drift and tests.
- **Drop:** Docker and devcontainer files, GCP Cloud Run/Cloud Tasks/Cloud SQL scripts, Channels (A only routes `http`), Tailwind, and the custom CMS. Also drop the hand-rolled JWT/AccessKey auth, the `/tasks/<name>/` endpoint, entitlements and `AccountRole`.
- **Stack:** Python 3.13, Django 5.2 LTS, DRF 3.18, drf-spectacular, SimpleJWT, django-environ, uv + `uv.lock`, ruff, mypy + django-stubs, pytest + factory-boy with an 85% coverage gate, `django-tasks` (the backport of Django 6's `django.tasks`) on a Postgres backend, Postgres 16 via psycopg 3 with a pool, optional Redis cache, structlog JSON logs, Sentry, gunicorn under systemd behind Caddy.
- **Biggest A defect:** `tasks/views.py` is an unauthenticated, CSRF-exempt endpoint that imports and calls any `<pkg>.<module>.<func>` with JSON kwargs from the request body. It is enabled by default because `METAVIVA_MODE` defaults to `all` (`metaviva/settings.py:19`, `metaviva/urls.py:17-20`). It must not be copied, and A's owner should be told (see §2.1).

---

## 1. KEEP — patterns worth carrying over (genericised)

| # | Pattern | Source | What to keep / how it changes |
|---|---|---|---|
| K1 | **One settings module per integration** that reads env and stays inert when unset | `metaviva/extended_settings/*.py` (e.g. `sentry.py` only inits when `SENTRY_DSN` is set; `email.py`, `stripe.py`, `cloudflare.py`, `storage.py`, `tasks.py`) | Keep as `config/settings/components/<topic>.py`. Each file declares only its own UPPER_CASE names and reads env through one shared `env` object. No project-specific defaults (A's `storage.py:9-15` hardcodes a real R2 account endpoint; `google.py` hardcodes bucket/CDN names). |
| K2 | **Process-role split from one codebase** | `METAVIVA_MODE` web/tasks/all (`metaviva/settings.py:14-19`, `metaviva/urls.py:15-20`) | Keep the idea: one codebase, several roles. Pick the role with the **systemd unit** (`{{project}}-web.service` runs gunicorn, `{{project}}-worker.service` runs the task worker), not with URL gating. Drop the HTTP task endpoint. |
| K3 | **Task seam: decorate a function, call `.delay()`, backend chosen by setting** | `tasks/methods.py:13-24` (`register` + `WORKER_METHOD` local/cloud_task/redis) | Same shape as Django's `django.tasks` API (`@task` + `.enqueue()`, backend in `TASKS` setting). Use the standard API instead of the home-made one. Keep "immediate in dev/tests, real queue in prod". |
| K4 | **Versioned API package** `api/urls.py` → `v1/` with `apis/`, `serializers/`, `filters/`, `tests/` and one `DefaultRouter` | `api/urls.py`, `api/v1/urls.py`, `api/v1/{apis,serializers,filters,tests}/` | Keep the layout. B already has it (`B:apps/api/v1/`). |
| K5 | **Public ID ≠ DB pk**; related fields resolve by public id | `metaviva/models.py:20-22` (`uid`), `api/v1/serializers/base.py` (`ForeignField`), `api/base_api.py:92-98` (`get_instance`) | Keep the principle; fix the implementation (UUIDField, `unique=True`; see §4). Rename `ForeignField` → `PublicIdRelatedField`. |
| K6 | **Typed domain exceptions with stable machine codes** | `metaviva/exceptions.py`; B adds 403/409 mapping (`B:config/exceptions.py`, `B:apps/api/base_api.py:721-736`) | Keep `code` + `message`, but translate in **one DRF `EXCEPTION_HANDLER`**, not a `handle_exception` override per viewset. A maps access-denied to **400** (`api/base_api.py:84-85`), which is wrong; B fixed it to 403. |
| K7 | **Owner filter** `?self=true` | `api/filters.py` (`SelfOwnedFilter`), `api/v1/filters/base.py` | Keep as an optional filter in `apps/api/filters.py`. Drop the `Meta.hide` hack. |
| K8 | **Log scrubbing of sensitive request fields** | `api/methods.py:63-70` (`clean_sensitive_data`); B widens the key list (`B:apps/api/methods.py:1076`) | Keep, as a structlog processor that redacts a configurable key set (password, token, otp, secret, authorization, …) everywhere, not only in API error logs. |
| K9 | **Structured JSON logs carrying service/environment fields** | `metaviva/utils/json_formatter.py`, `extended_settings/logging.py` | Keep the fields (`service`, `environment`, `severity`). Implement with structlog + django-structlog, which adds `request_id` and `user_id`. |
| K10 | **Signed webhook receiver with a status-guarded transition and generic dispatch** | `payments/views.py` (Stripe signature check, `PENDING/PROCESSING → COMPLETE`, `content_object.handle_payment()`) | Keep as an **optional `payments` seam**: verify signature, persist the event id (dedupe), transition idempotently, dispatch through a registry/GenericFK, return 2xx for unknown events. Fix A's issues (§2.6). |
| K11 | **Thin vendor client module** (`get/post/put` around one base URL + auth header) | `streams/cloudflare.py` | Keep the shape for `integrations/<vendor>/client.py`. Add httpx, timeouts, retries, typed errors and no secret logging. |
| K12 | **Outbound message log + template render + "no key → log and skip" dev fallback** | `messaging/models.py` (`EmailMessage`), `messaging/methods.py:15-35` | Keep the "persist what we sent, with status" idea in an optional `notifications` app. Send through django-anymail (Mailgun or any provider) via a task, never inline in the request. |
| K13 | **Abstract OTP token** (expiry + one-shot `used_on`) | `accounts/models.py:69-90`, `accounts/methods.py`; B: `issue_otp`, `_get_valid_otp` | Keep, hardened (hashed code, attempt limit, CSPRNG, throttled endpoints; §2.3). |
| K14 | **EXIF-normalising image field** | `metaviva/models.py:155-182` (`CustomImageField`); B copy in `B:config/models.py` | Keep in the optional `files` app, not in core models. |
| K15 | **Pre-push gate**: lint → format check → `makemigrations --check --dry-run` → tests | `bin/pre-push.sh` | Keep the sequence. Express it once in `Makefile` (`make ci`) and call it from pre-commit's `pre-push` stage and from GitHub Actions. |
| K16 | **CI essentials**: Postgres service DB, `concurrency: cancel-in-progress`, migration-drift check | `.github/workflows/workflow.yml:1-60` | Keep. The Postgres service container runs on GitHub's runner, not on this VPS, so the Docker ban doesn't apply there. Drop everything GCP/Slack/rclone. |
| K17 | **Immutable, content-addressed static release** (`STATIC_URL=…/web/<git-sha>/`) | `bin/deploy.sh:20-25` | OPTIONAL, docs only. The default is whitenoise `CompressedManifestStaticFilesStorage` (hashed filenames), which gives the same cache-busting without a CDN step. |
| K18 | From **B**: settings split, `BaseREST`/`ReadOnlyREST` built on DRF mixins with `lookup_field`, `permissions.py` (`IsOwner`, `IsOwnerOrReadOnly`, `IsAdminOrReadOnly`), `pagination.py` (Standard + Cursor), SimpleJWT rotate+blacklist config, production security block, whitenoise wiring, root `conftest.py` fixtures, `Makefile help`, `docs/adding-a-new-app.md` | `B:config/settings/*`, `B:apps/api/*`, `B:conftest.py`, `B:Makefile`, `B:docs/` | Reuse nearly verbatim, adapted to the decisions in §3–4. |

Explicitly **not** kept: ASGI/Channels (A's `metaviva/asgi.py` only routes `"http"`, and `CHANNEL_LAYERS` in `extended_settings/channels.py` has no consumers anywhere: dead weight). It becomes an optional add-on, documented only. Also not kept: the CMS app (`cms/`, django-autocomplete-light, widgets) because Django admin covers it, Tailwind/theme, `bson` ObjectIds, Firebase/FCM, Twilio, web3/eth, and uwsgi.

---

## 2. LACKING / SMELLS

Severity: **C**ritical / **H**igh / **M**edium / **L**ow. "A+B" means the defect also exists in the partial template and must be fixed there.

### 2.1 Security

| Sev | Finding | Where |
|---|---|---|
| **C** | **Arbitrary function invocation over HTTP.** `task_handler` is `@csrf_exempt`, unauthenticated, takes `task_name` from the URL and calls `importlib.import_module(a.b).c(**json_body)` (`tasks/methods.py:37-46`). It is mounted when `MODE in ["tasks","all"]` and the default is `all`, so every web instance exposes it. Any importable 3-segment callable (project, stdlib or third-party) can be called with attacker-chosen kwargs. Failures return **204**, so attempts aren't even visible as errors. | `tasks/views.py`, `tasks/urls.py`, `metaviva/urls.py:15-20`, `metaviva/settings.py:19` |
| **C** | **Slack incoming-webhook URL committed** in the workflow `env`. Treat it as leaked: rotate it and move it to `secrets.*`. | `.github/workflows/workflow.yml:5` |
| **H** | Hardcoded `SECRET_KEY` (`django-insecure-…`) and `JWT_SECRET` default `"i-am-not-very-secure"`; `DEBUG` defaults to **true**. Any deploy missing env vars boots insecure instead of failing. | `metaviva/settings.py:25,28,150` |
| **H** | Home-made auth: the "JWT" wraps an access id plus a **plaintext random password** with no `exp`. Every request runs `bcrypt.checkpw` (CPU-heavy, so a cheap DoS vector). A new `AccessKey` row is created per login and never expires or gets revoked; there's no logout. | `api/methods.py:17-51,85-101`, `api/models.py`, `api/authentication.py` |
| **H** | OTP generated with `random.choice` (not a CSPRNG), stored in plaintext, **no attempt limit and no throttling** on login/OTP/reset, so brute force is open. **A+B** (B still uses `random.choice`, `B:apps/api/methods.py:1084-1088`, and has no throttles). | `api/methods.py:54-60`, `api/v1/apis/account.py` |
| **H** | User enumeration: resend-otp and reset-password answer "We could not find any user with this username." (B fixed this with a vague message.) | `api/v1/apis/account.py:106-110,186-190` |
| **H** | `CORS_ALLOW_ALL_ORIGINS = True` in base settings. No HSTS, SSL redirect, secure cookies or proxy-SSL header anywhere. `manage.py check --deploy` would fail on several checks. | `metaviva/settings.py:34` |
| **M** | Middleware order: `CommonMiddleware` before `SecurityMiddleware`, `CorsMiddleware` **last** (it must sit before `CommonMiddleware`). | `metaviva/settings.py:71-80` |
| **M** | `CSRF_TRUSTED_ORIGINS` derived from `ALLOWED_HOSTS` (**A+B**). That couples two separate concerns and breaks with wildcard hosts. | `metaviva/settings.py:33`, `B:config/settings/base.py:27` |
| **M** | `DEFAULT_PERMISSION_CLASSES = AllowAny` (**B**). Endpoints are public unless someone remembers otherwise. A relies on a per-class `REQUIRES_AUTH` flag defaulting to `False`. | `B:config/settings/base.py:136`, `api/base_api.py:19` |
| **M** | Error logging dumps full request bodies and tracebacks at ERROR for **every** handled exception, including 4xx validation errors. A only redacts `password`/`private_key`, so OTPs and tokens reach logs. | `api/base_api.py:51-90` |
| **M** | GCP CI auth uses a long-lived service-account JSON key; installs rclone via `curl … \| sudo bash`. | `workflow.yml` (`credentials_json`, "Install rclone") |
| **L** | `bin/migrate.sh` tunnels from a laptop into **production** Cloud SQL and runs `migrate`. That makes direct prod schema changes easy. | `bin/migrate.sh` |

### 2.2 Correctness / latent crashes

| Sev | Finding | Where |
|---|---|---|
| **H** | Settings referenced but never defined: `REDIS_WORKER_HOST`, `REDIS_WORKER_PASSWORD`, `REDIS_WORKER_QUEUE_NAME`, `REDIS_MONITOR_CHANNEL_NAME`, `MONITOR_SERVICE_METHOD`, `TWILIO_*`, `FIREBASE_SERVER_KEY`. Any `redis`/monitor/SMS/FCM path raises `AttributeError`. | `tasks/methods.py:75-108`, `messaging/methods.py:83-149` |
| **H** | `_check_entitlements` reads `request.user.account.entitlements`, but `Account` has no such field, so any API that sets `ENTITLEMENTS` crashes. **B** copied the concept (guarded with `getattr`). | `api/base_api.py:45-49`, `accounts/models.py` |
| **M** | `EmailMessage.render_body(user=…)` reads `user.details.preferred_language`; no `details` relation exists. | `messaging/models.py:47` |
| **M** | `send_email`: on non-200 it sets `status=ERROR` then `return`s **before `save()`**, so failures are never persisted. Mutable default `inlines=[]`. | `messaging/methods.py:15,26,65-75` |
| **M** | `USE_TZ = False` while code mixes `datetime.utcnow()`, `timezone.now()` and `datetime.now(tz)`. Naive and aware datetimes get compared. | `metaviva/settings.py:142`, `messaging/models.py:20-26`, `accounts/methods.py`, `metaviva/models.py:62` |
| **M** | `Account.account_role` FK uses `on_delete=DO_NOTHING`, so deleting a role leaves dangling FKs and integrity errors. | `accounts/models.py:24-26` |
| **M** | Network calls with **no timeout**: Mailgun, Cloudflare, FCM. `res.json()["result"]` has no error handling. A hung vendor hangs a web worker. | `messaging/methods.py:61,135`, `streams/cloudflare.py:22-29` |
| **M** | External API call inside `Model.save()` (contract creation). That's a side effect in the ORM layer and runs on every first save, including tests and admin. | `metaviva/models.py:100-125` |
| **M** | Stripe webhook: `request.META["HTTP_STRIPE_SIGNATURE"]` raises `KeyError` → 500 when the header is missing. Returns **400 for an unknown or already-completed tx**, which makes Stripe retry for days. No event-id dedupe. Logs full payloads (PII). | `payments/views.py:24,53,59` |
| **L** | FCM legacy HTTP API (`fcm.googleapis.com/fcm/send`) was shut down by Google in 2024; this code is dead. | `messaging/methods.py:105-149` |
| **L** | Dead stubs: `DomainMiddleware: pass`, `DjangoGCloudStorage: pass`. `settings.DATABASES` sqlite block is overwritten by `extended_settings/database.py`, so "sqlite fallback" (per AGENTS.md) never happens. | `metaviva/middleware.py`, `metaviva/utils/gce_storage.py`, `metaviva/settings.py:108-113` |
| **L** | `AccountAPI.update(pk)` ignores `pk`; `list` is "abused" to return the current user. | `api/v1/apis/account.py:237-259` |

### 2.3 Platform / EOL / upgrade blockers

- **Django 4.1.7 is EOL** (security support ended Dec 2023). **Python 3.10 reached EOL in Oct 2026.** Every pinned dependency is from early 2023 (`requirements.txt`: DRF 3.14, sentry-sdk 1.12, stripe 5.3, Pillow 9.4 with known CVEs, cryptography 39).
- `DEFAULT_FILE_STORAGE` was removed in Django 5.1 (replaced by `STORAGES`), which blocks the upgrade (`extended_settings/storage.py:3`). Engine string `postgresql_psycopg2` is a legacy alias; use `postgresql` with psycopg 3 (`extended_settings/database.py:5`, also `B:config/settings/production.py:272`).
- `requirements.txt` is one flat list of 140 pins mixing runtime, dev (black, flake8, ipython, cookiecutter) and domain (web3, eth-*) packages. No lockfile hashes, no dev/prod split. CI then installs with `--upgrade --upgrade-strategy eager`, **ignoring the pins**, so builds aren't reproducible (`workflow.yml` "Setup Environment").
- CI uses retired runners and actions (`ubuntu-20.04`, `actions/checkout@v2`, `setup-python@v2`, `setup-node@v1`, Node 17.8 EOL). Tests run only on PRs, never on push.
- **B** is on Python 3.11 with no lockfile, black/isort/flake8 instead of ruff, sentry/storages commented out, and **no git history**.

### 2.4 Structure / design smells

- Settings: `load_dotenv()` at import plus 14 star-imports in an arbitrary order (`metaviva/settings.py:3-7,151-164`). There's no environment split and nothing fails fast. **B** has two competing selectors (`DJANGO_ENV` in `B:config/settings/__init__.py` and direct `DJANGO_SETTINGS_MODULE` in Makefile/pytest). Its development settings **force SQLite**, so dev differs from prod, and A's `ArrayField` models wouldn't even work.
- Base model (**A+B**): `uid` is `CharField(32)` with `db_index` but **not unique**. `actor` FK on *every* model blurs "owner" and "creator". A sets `ordering = ["-uid"]` on 35 models, so every query gets an implicit `ORDER BY` (`metaviva/models.py:20-28`). A's core models import a blockchain client (`metaviva/models.py:14`): domain code leaking into the core.
- Stock `auth.User` + `Account` one-to-one profile (**A+B**). Every request needs a join, and the custom-user migration later is painful. `AccountRole` duplicates Django Groups.
- `last_activity` written on **every authenticated request** (A saves the whole row; B uses `update_fields`, but `auto_now=True` still fights it): write amplification and lock contention (`api/base_api.py:34-43`, `B:apps/api/base_api.py:705-713`).
- Business logic lives in `methods.py` modules, views and `save()` with no consistent split. Views call `quick_send_email` synchronously inside `@atomic`, so a vendor outage rolls back signups (`api/v1/apis/account.py:73-97`).
- `BaseREST` in A hand-rolls list/create/update instead of DRF mixins, so filtering and permissions are bypassed (`api/base_rest.py`). B fixed this.

### 2.5 Testing, typing, performance, observability

- **Tests:** about 25 `def test_` across 1,100 lines (`api/tests.py` has 0 and is a helper base; `api/v1/tests/test_scans.py` has 11). There's no coverage measurement, no factories, and **no auth/OTP flow tests**. A global monkey-patch (`peppermint.create_contract = fake…`) is never restored (`api/tests.py:9-19`). B has about 15 pytest tests and no coverage gate.
- **N+1:** 3 uses of `select_related`/`prefetch_related` in the whole codebase against 25 `SerializerMethodField`s. Example: `EventSerializer.get_actor` builds a nested `AccountSerializer` per row (`api/v1/serializers/event.py:29-33`), which means user + account + role queries for each item. `BaseREST.list` gives no hook for `select_related` (`api/base_rest.py:14-30`). Nothing detects regressions.
- **Typing:** effectively none. No mypy, no stubs, no `py.typed` discipline.
- **Observability:** uwsgi `disable-logging = true` (no access log, `.files/uwsgi.ini`). No request ID. Code logs through the root logger (`logging.error(...)`) and f-strings instead of module loggers (`api/base_api.py:70`, `messaging/methods.py`). Sentry has no traces, release or PII settings. No health endpoints.

### 2.6 Deploy coupling

- `Dockerfile` (root, `python:3.10` full image, runs as root, **no CMD**), `.devcontainer/*`, `bin/build.sh` (docker push to Artifact Registry), `bin/deploy.sh` (gcloud run + Slack), `bin/utils.sh` (`proj_check` requires a specific gcloud project), `bin/migrate.sh` (Cloud SQL proxy), `tasks/methods.py:51-56` (hardcoded GCP project/region). None of this can run on this VPS, where Docker is banned.
- **B** ships `compose.yaml`, `docker/Dockerfile.prod`, `.devcontainer/`, `make docker-*`, which contradicts the server rules.

---

## 3. TARGET STACK (pinned; exact versions locked in `uv.lock`)

`pyproject.toml` uses compatible ranges (`>=X.Y.Z,<next-minor/major`); `uv.lock` holds the exact pins and is committed. Versions below were checked on PyPI on 2026-12-01.

| Concern | Choice & pin | Why |
|---|---|---|
| Python | **3.13** (`requires-python = ">=3.13,<3.14"`, `.python-version`), installed with `uv python install 3.13` (3.13.14 available) | 3.12 is the floor for Django 6 later. 3.13 is mature, and the server's system Python 3.12 stays untouched. Move to 3.14 when bumping to Django 6.2 LTS (this also gives native `uuid.uuid7`). |
| Framework | **Django 5.2.19** (`>=5.2.19,<5.3`) | LTS, supported to Apr 2028. 6.1 is current, but the next LTS is 6.2 (Apr 2027); jump LTS→LTS. |
| API | **djangorestframework 3.18.3** (requires Django ≥5.2) · **django-filter 26.2** · **django-cors-headers 4.9.0** | DRF and django-filter are proven; B already uses them. |
| OpenAPI | **drf-spectacular 0.30.0** | Gives the schema at `/api/schema/` and Swagger at `/api/docs/` (DEBUG or staff only). CI runs `spectacular --validate --fail-on-warn` so the contract stays honest. |
| Auth | **djangorestframework-simplejwt 5.5.1** with `token_blacklist`; access 15 min, refresh 7 d, rotate + blacklist; **argon2-cffi 25.1.0** with `Argon2PasswordHasher` first | Replaces A's bcrypt-per-request scheme. Already configured in B. |
| Config | **django-environ 0.14.0** | Settings are Django module constants. django-environ parses `DATABASE_URL`/`CACHE_URL`/`EMAIL_URL` natively and `env("SECRET_KEY")` with no default fails fast. pydantic-settings would add a typed model plus a translation layer (and dj-database-url) for about 25 variables that django-stubs and `check --deploy` already guard. Fewer pieces wins. |
| Deps/tooling | **uv 0.11.x** (installed: 0.11.26), `uv.lock`, `uv sync --frozen` in CI and on deploy | Fast, one tool for venv, Python and lockfile. Matches the "per-project .venv" rule. |
| Lint/format | **ruff 0.17.6** (lint + format; rules `E,F,W,I,B,UP,DJ,S,SIM,RUF,PL` with sensible ignores; line length 120) | Replaces black, isort and flake8 (three tools, three configs). `S` (bandit) would have flagged the `random` OTP and the request-less timeouts. |
| Types | **mypy 1.19.1** + **django-stubs[compatible-mypy] 5.2.9** + **djangorestframework-stubs 3.16.8** | django-stubs 5.2.x matches Django 5.2 and requires `mypy<1.20` (do **not** take mypy 2.x or django-stubs 6.x). Strict on `apps/core`, `apps/accounts` and `config/`; `disallow_untyped_defs` for new apps. |
| Tests | **pytest 9.2.0**, **pytest-django 4.14.0**, **factory-boy 3.3.3**, **pytest-cov 7.1.0**, **pytest-xdist 3.8.0** | Gate: `--cov-fail-under=85` (branch coverage). `django_assert_max_num_queries` on every list endpoint guards against N+1. |
| Background jobs | **django-tasks-db 0.13.0 with `[compat]`** (pulls **django-tasks 0.12.0**, the backport of Django 6's built-in `django.tasks`). Worker: `manage.py db_worker` under systemd. Periodic jobs: **systemd timers** → management commands. | **Decision:** use the standard Django Tasks API. On Django 6.2 the upgrade is an import swap (`django_tasks` → `django.tasks`), not a rewrite. The queue lives in Postgres, so there's no broker and no second stateful service. Rejected: **Celery 5.7**, which needs broker + beat + result backend for a template whose jobs are "send email, clean up tokens". Rejected: **procrastinate 3.12**, which is good (retries, cron) but non-standard, so it's lock-in we'd undo at 6.2. Rejected: **Cloud-Tasks-style HTTP endpoints**, which are GCP-coupled and caused the critical hole in A. Gap: no built-in retries. The template ships a small `retry_on(exc, max_attempts)` helper that re-enqueues with a counter in kwargs, plus a test. If a project later needs heavy fan-out or exact cron, swap the backend; the call sites don't change. |
| DB | **PostgreSQL 16** (server-side), **psycopg[binary,pool] 3.3.9**, Django native pool (`OPTIONS={"pool": True}`), `CONN_HEALTH_CHECKS=True`, `ATOMIC_REQUESTS=False` | Dev, CI and prod are all Postgres, so they match. SQLite only for a `--sqlite` smoke target if the owner wants one (Q2). |
| Cache | Django built-in `RedisCache` + **redis 8.2.0**, selected by `CACHE_URL`. Fallback: `DatabaseCache` (prod without Redis), `LocMemCache` (tests) | Throttle counters must be shared across gunicorn workers, so LocMem is wrong in prod. Redis is a SHOULD, not a MUST. Redis isn't installed on this VPS today (Q2). |
| Logging | **structlog 26.1.0** + **django-structlog 11.0.0**: JSON to stdout (journald) in prod, console renderer in dev; `request_id` (honours `X-Request-ID` from Caddy), `user_id`, redaction processor (K8) | One logging pipeline for app, request and task logs. Plays well with Sentry breadcrumbs. |
| Errors/APM | **sentry-sdk[django] 3.0.2**: init only when `SENTRY_DSN` is set; `release` = git SHA; `send_default_pii=False`; `traces_sample_rate` from env (default 0) | Same "inert unless configured" seam as A (K1). Note this is SDK **major 3**; follow its migration notes and don't copy 1.x/2.x init snippets. |
| Brute force | **DRF `ScopedRateThrottle`** on `auth.login`, `auth.otp`, `auth.reset` (e.g. `5/min`, `20/hour`) **plus** an OTP `attempts` counter (lock after 5). **django-axes 9.1.0 is OPTIONAL** (only if `/admin/` is exposed publicly). | Throttles cover the API, and the per-OTP counter is the real defence. Axes adds a model and middleware that most API-only projects don't need. |
| CORS | django-cors-headers: explicit `CORS_ALLOWED_ORIGINS` from env, never allow-all outside `local` | Fixes A's allow-all default. |
| Security headers | Django `SecurityMiddleware` settings in `production.py` (HSTS 1y + subdomains, SSL redirect, secure cookies, `SECURE_PROXY_SSL_HEADER`, `SECURE_REFERRER_POLICY="same-origin"`, `SECURE_CROSS_ORIGIN_OPENER_POLICY`, `X_FRAME_OPTIONS="DENY"`). CSP: **OPTIONAL** django-csp 4.0 only if the project serves HTML beyond admin. | `manage.py check --deploy --fail-level WARNING` must pass in CI with production settings. |
| Health | Own `apps/health` (~50 lines): `/healthz` (process alive, no I/O) and `/readyz` (DB `SELECT 1`, cache round-trip if configured, `MigrationExecutor` has no unapplied migrations → 503 otherwise). | django-health-check 4.11 now needs Python ≥3.14, and it's more than needed. |
| Static/media | **whitenoise 6.12.0** (manifest storage). **django-storages[s3] 1.14.6** OPTIONAL via `STORAGES["default"]` when `AWS_STORAGE_BUCKET_NAME` is set (works for S3, R2, MinIO) | Carries over from B. |
| Email | **django-anymail[mailgun] 15.3** OPTIONAL; default `EMAIL_URL=consolemail://` in local | Provider swap is an env change; replaces A's raw `requests.post`. |
| HTTP clients | **httpx 0.29.0** for vendor clients with explicit `timeout` | Fixes the no-timeout calls (§2.2). |
| App server | **gunicorn 27.0.1**, WSGI, `gthread` workers (`workers = 2*CPU+1`, `threads=4`, `timeout=30`, `max_requests=1000` with jitter), bound to `127.0.0.1:<port>`, behind **Caddy** via `dev-deploy {{project}} proxy <port>` | DRF is sync, so WSGI is the simpler and faster default. ASGI (`uvicorn-worker 0.4.0` + `uvicorn 0.55.0`, `channels 4.3.2`) is an **OPTIONAL** documented add-on for websockets. |
| Hooks | **pre-commit 4.7.0**: ruff, ruff-format, mypy (local hook through uv), `check-added-large-files`, `detect-private-key`, `gitleaks` (pre-commit hook binary, not a container); `pre-push` stage runs `make ci-fast` | Prevents a repeat of the committed webhook URL. |
| CI | GitHub Actions: `astral-sh/setup-uv`, Python 3.13, `services: postgres:16` (on GitHub's runner); jobs: lint (ruff + mypy), test (pytest + coverage gate), checks (`makemigrations --check --dry-run`, `check --deploy` with prod settings and dummy env, `spectacular --validate`). Triggers: PRs and pushes to any branch. **No deploy job.** | Deploys are local by convention ("build + restart from current branch"). |
| Container | **Not shipped.** `docs/deploy.md` gets a short "if you must containerise elsewhere" appendix (prose only, no Dockerfile in repo). | The server bans Docker. |

**Not in the template:** Celery, Channels (by default), Tailwind, django-extensions (dev-group only, optional), debug-toolbar (dev-group only), GraphQL, multi-tenancy.

---

## 4. ARCHITECTURE

### 4.1 Directory layout (MUST)

```
{{project}}/
├── pyproject.toml            # deps (+ [dependency-groups] dev), ruff, mypy, pytest, coverage config
├── uv.lock  .python-version  .env.example  .pre-commit-config.yaml  Makefile  README.md  AGENTS.md
├── manage.py                 # defaults DJANGO_SETTINGS_MODULE=config.settings.local
├── config/
│   ├── settings/
│   │   ├── base.py           # env = environ.Env(); read .env if present; INSTALLED_APPS, MIDDLEWARE, AUTH_USER_MODEL
│   │   ├── components/       # one file per concern (K1): database, cache, rest, auth, logging,
│   │   │                     #   sentry, storage, email, tasks, security, cors
│   │   ├── local.py          # DEBUG on, console email, ImmediateBackend tasks, CORS open to localhost
│   │   ├── test.py           # fast hasher, DummyBackend/Immediate tasks, LocMem cache, no throttle
│   │   └── production.py     # DEBUG off, required env, security block, whitenoise manifest
│   ├── urls.py  wsgi.py  asgi.py
├── apps/
│   ├── core/                 # base models, exception handler, PublicIdRelatedField, request-id, typing helpers
│   ├── accounts/             # custom User, auth flows (register/OTP/login/refresh/logout/reset), me
│   ├── api/                  # router per version, BaseREST/ReadOnlyREST, permissions, pagination, filters, schema
│   │   └── v1/  urls.py
│   ├── health/               # /healthz /readyz
│   └── (optional) notifications/ files/ payments/   # see §5
├── integrations/             # optional vendor clients (httpx) — only added with the app that uses them
├── deploy/
│   ├── systemd/{{project}}-web.service  {{project}}-worker.service  {{project}}-cleanup.{service,timer}
│   └── gunicorn.conf.py
├── docs/  (adding-an-app.md, api-conventions.md, deploy.md, upgrading-to-django-6.md)
└── tests/ (cross-app: settings checks, schema snapshot)  + per-app tests/ packages
```

### 4.2 Code organisation inside an app (MUST)

```
apps/<name>/  models.py  admin.py  services.py  selectors.py  tasks.py  api/{serializers.py,views.py,urls.py}  tests/{factories.py,test_*.py}
```

- **services.py**: functions that write. They take keyword args, run inside `transaction.atomic()` where needed, enqueue tasks via `transaction.on_commit(lambda: task.enqueue(...))`, and raise `core.exceptions.*`. Serializers validate shape only; services own the business rules.
- **selectors.py**: functions that return querysets/objects, **always** with the `select_related`/`prefetch_related` the matching serializer needs. Views call selectors in `get_queryset()`.
- Views stay thin: parse → service/selector → serialize. A's `methods.py` grab-bag becomes these two files. No class-based service layer and no repositories; plain functions, which are enough.

### 4.3 Settings (MUST)

- One entry per environment: `DJANGO_SETTINGS_MODULE=config.settings.{local|test|production}`. Remove B's `DJANGO_ENV` switch so there's a single selector.
- `production.py`: `SECRET_KEY = env("SECRET_KEY")`, `ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")`, `DATABASES = {"default": env.db("DATABASE_URL")}`, all with **no defaults**. Startup fails if they're missing.
- `CSRF_TRUSTED_ORIGINS` and `CORS_ALLOWED_ORIGINS` are separate env lists, never derived from hosts.
- `USE_TZ = True`, `TIME_ZONE = "UTC"`, `DEFAULT_AUTO_FIELD = BigAutoField`.
- CI asserts `python manage.py check --deploy --fail-level WARNING --settings=config.settings.production` passes with dummy env.

### 4.4 Models

| Item | Level | Decision |
|---|---|---|
| `TimeStampedModel` (`created_at`, `updated_at`, both indexed only where queried) | MUST | Abstract, in `apps/core/models.py`. No default `ordering`; ordering is explicit per query/view. |
| `PublicIdModel`: `public_id = UUIDField(default=uuid.uuid4, unique=True, editable=False)`; keep `BigAutoField` pk | MUST | The integer pk keeps joins and indexes small and the admin readable. The API exposes only `public_id` (`lookup_field="public_id"`). Fixes A/B's non-unique `CharField` uid. Switch the default to `uuid.uuid7` with Python 3.14. |
| Custom `User(AbstractUser)` from day one: `email` unique as `USERNAME_FIELD`, `username` removed, `display_name`, `email_verified_at`, `last_seen_at` | MUST | No `Account` profile and no `AccountRole`. Roles use Django `Group` + permissions. `last_seen_at` updated at most once per 5 min (cache-guarded). |
| `OwnedModel` mixin (`owner` FK) | OPTIONAL | Replaces the blanket `actor` on every model. Use it only where ownership is real. |
| Soft delete | OPTIONAL (not shipped) | It complicates every queryset and unique constraint. Document a `deleted_at` + manager recipe in docs only. |
| Audit log | OPTIONAL (not shipped) | Ship structured `audit` log events from services (`log.info("audit", action=…, actor=…, target=…)`). A DB audit table or django-simple-history is a project decision. |

### 4.5 API conventions

| Item | Level | Decision |
|---|---|---|
| URL versioning `/api/v1/…` via `include` (no DRF `URLPathVersioning` magic) | MUST | Matches K4. `v2` is a new package when needed. |
| `DEFAULT_PERMISSION_CLASSES = [IsAuthenticated]` | MUST | Public endpoints opt out explicitly with `AllowAny` (auth, health, schema). Drop `REQUIRES_AUTH`/`ENTITLEMENTS` flags; use DRF permission classes (B's `IsOwner`, `IsOwnerOrReadOnly`, `IsAdminOrReadOnly`, plus `HasModelPerm` for Group perms). |
| Error envelope via `REST_FRAMEWORK["EXCEPTION_HANDLER"]="apps.core.exceptions.handler"` | MUST | `{"error": {"code": "validation_error", "message": "…", "fields": {"email": ["…"]}, "request_id": "…"}}`. Maps DRF errors, `Http404`, `PermissionDenied`, and core exceptions (`NotFound` 404, `Forbidden` 403, `Conflict` 409, `BusinessRuleError` 422). Unhandled errors → 500 with no internals; Sentry captures them automatically. 4xx logged at INFO without bodies; 5xx at ERROR. Documented in the OpenAPI schema via a spectacular extension. |
| Pagination: `StandardPagination` (page/page_size, max 100) default; `TimelinePagination` (cursor) available | MUST | From B. |
| Filtering: django-filter + `SearchFilter` + `OrderingFilter` with explicit `ordering_fields` | MUST | From B. |
| Throttling: anon `60/min`, user `600/min`, scoped `auth` `5/min` | MUST | Rates come from env. |
| OpenAPI schema + docs | MUST | Schema is public in local only; staff-only in production. |
| Idempotency keys (`Idempotency-Key` header on unsafe methods) | OPTIONAL | Shipped only inside the optional `payments` app (webhook event-id dedupe table). A generic middleware isn't earned yet. |
| Feature flags | OPTIONAL (not shipped) | Env booleans in `components/features.py`. Reach for django-waffle only when per-user rollout is needed. |
| Request ID: accept/propagate `X-Request-ID`, echo in response header | MUST | Via django-structlog. |

### 4.6 Auth flows (MUST, in `accounts`)

`POST /api/v1/auth/register` → creates the inactive-email user, issues an OTP and enqueues the email task · `POST /auth/verify-email` · `POST /auth/resend-otp` (always 202 with a vague message) · `POST /auth/login` (SimpleJWT pair; rejects unverified with the same generic error unless `ALLOW_UNVERIFIED_LOGIN`) · `POST /auth/refresh` · `POST /auth/logout` (blacklists the refresh token) · `POST /auth/password-reset` · `POST /auth/password-reset/confirm` · `GET/PATCH /api/v1/me`.

OTP: 6 digits from `secrets.randbelow`, stored as `HMAC-SHA256(SECRET_KEY, purpose|user_id|code)`, compared with `hmac.compare_digest`, `attempts` incremented on every miss and locked at 5, expiry from `OTP_TTL_MINUTES` (default 10). Issuing a new code invalidates earlier ones for the same purpose. Purge with `cleanup_auth_tokens` (systemd timer, daily) together with `flushexpiredtokens`.

### 4.7 Runtime topology (MUST)

- `{{project}}-web.service`: `uv run gunicorn config.wsgi -c deploy/gunicorn.conf.py` on `127.0.0.1:$PORT`, `EnvironmentFile=…/.env` (chmod 600), `Restart=on-failure`, `User=ubuntu`, hardening (`NoNewPrivileges`, `ProtectSystem=strict`, `ReadWritePaths=` media dir).
- `{{project}}-worker.service`: `uv run python manage.py db_worker`.
- `{{project}}-cleanup.timer`: daily `prune_db_task_results`, `flushexpiredtokens`, `cleanup_auth_tokens`.
- `make deploy` builds locally on the current branch: `uv sync --frozen --no-dev` → `collectstatic` → `check --deploy` → `systemctl --user restart` (or sudo per server setup). It **never** runs `migrate`; it prints `showmigrations --plan | grep "\[ \]"` and stops if anything is unapplied, asking for an explicit `make migrate CONFIRM=yes` that only the owner runs.
- Caddy: `dev-deploy {{project}} proxy $PORT`. Caddy terminates TLS and sets `X-Forwarded-Proto`, which matches `SECURE_PROXY_SSL_HEADER`.

---

## 5. MODULES

| App | Ships | Responsibility |
|---|---|---|
| `apps.core` | **core** | Abstract base models, exception types + DRF exception handler, `PublicIdRelatedField`, structlog redaction processor, `retry_on` task helper, shared test utilities. No models of its own. |
| `apps.accounts` | **core** | Custom `User`, OTP model, auth/OTP/reset/me endpoints, admin, `cleanup_auth_tokens` command, email-sending tasks (through Django's mail API). |
| `apps.api` | **core** | Version routers (`v1/urls.py`), `BaseREST`/`ReadOnlyREST`, permissions, pagination, filters, schema/docs URLs. Holds no business logic. |
| `apps.health` | **core** | `/healthz` liveness and `/readyz` readiness (DB, cache, migrations). |
| tasks wiring | **core (settings only)** | `components/tasks.py`: `ImmediateBackend` local/test, `DatabaseBackend` prod, worker unit. Not a separate app. |
| `apps.notifications` | optional | Outbound email log (K12) + `send_templated_email` task through anymail; templates in `templates/email/`. |
| `apps.files` | optional | Upload model, validators (size, MIME via `filetype`), EXIF-normalising image field (K14), S3/R2 storage via `STORAGES`. Port of `B:apps/media`. |
| `apps.payments` | optional | Stripe seam (K10): `PaymentIntent`-agnostic `Payment` model with GenericFK target, signed webhook view, `WebhookEvent` dedupe table, `on_paid` registry. |
| ASGI/Channels | optional, docs only | Recipe to add `channels` + uvicorn worker for websockets. |

"Optional" apps live on a branch or in `docs/recipes/` until M8 decides (Q3). The core template stays small.

---

## 6. IMPLEMENTATION PLAN

Each milestone is one delegated agent run on its own feature branch (`tmpl/mN-<slug>`) in a **new repo** `~/code/work/django-template` (after `git init`, Q1). Each run ends with the listed commands green and their real output pasted in the report. **No migrations are applied by agents**; agents run `makemigrations` and tests use the pytest-django test database (created and destroyed by the test runner on the CI/local Postgres), which is not an applied migration against a real DB. If the owner considers that disallowed locally, tests run in CI only (Q2).

**M1 — Skeleton & tooling**
- Deliverables: `git init` (branch `main` untouched after the initial commit; work on `tmpl/m1-skeleton`). `pyproject.toml` with deps + dev group, `uv.lock`, `.python-version` (3.13), ruff + mypy + pytest config, `Makefile` (`help install run test lint fmt typecheck check ci`), `.pre-commit-config.yaml`, `.env.example`, `.gitignore`. Remove Docker/compose/devcontainer/Tailwind and the committed `db.sqlite3` from B.
- Verify: `uv sync --frozen && uv run ruff check . && uv run ruff format --check . && uv run mypy . && uv run python manage.py check` · `uv run pre-commit run --all-files`

**M2 — Settings & config**
- Deliverables: `config/settings/{base,local,test,production}.py` + `components/*`, django-environ, Postgres via `DATABASE_URL` + pool, cache via `CACHE_URL`, security block, CORS/CSRF lists, structlog + django-structlog, Sentry seam (inert without DSN).
- Verify: `uv run python manage.py check` · `DJANGO_SETTINGS_MODULE=config.settings.production SECRET_KEY=x ALLOWED_HOSTS=example.com DATABASE_URL=postgres://u:p@localhost/db CSRF_TRUSTED_ORIGINS=https://example.com uv run python manage.py check --deploy --fail-level WARNING` · negative case: unset `SECRET_KEY` under production → `ImproperlyConfigured` (pytest `tests/test_settings.py`).

**M3 — core + custom User + API base**
- Deliverables: `apps/core` (base models, exception handler, envelope, `PublicIdRelatedField`, redaction), `apps/accounts.User` (email login, migrations **generated only**), `apps/api` (BaseREST/ReadOnlyREST ported from B with `public_id`, permissions, pagination, filters), `DEFAULT_PERMISSION_CLASSES=IsAuthenticated`, drf-spectacular wired.
- Verify: `uv run python manage.py makemigrations --check --dry-run` (after generating) · `uv run pytest apps/core apps/api -q` · `uv run python manage.py spectacular --validate --fail-on-warn --file /tmp/schema.yml`

**M4 — Auth flows**
- Deliverables: register/verify/resend/login/refresh/logout/reset/me endpoints, hashed OTP with attempt lock, scoped throttles, email via Django mail API + task enqueue on commit, factories, tests including negatives (wrong OTP ×5 → locked, expired OTP, enumeration-safe responses identical for existing/non-existing email, throttle 429, blacklisted refresh rejected).
- Verify: `uv run pytest apps/accounts -q --cov=apps/accounts --cov-fail-under=90` · `uv run ruff check . && uv run mypy apps/accounts`

**M5 — Tasks, health, ops**
- Deliverables: `components/tasks.py` (Immediate/Dummy/DB backends), `retry_on` helper + test, `apps/health` (`/healthz`, `/readyz` with 503 paths tested), `cleanup_auth_tokens` command, `deploy/systemd/*` units + timer, `deploy/gunicorn.conf.py`, `make deploy` (refuses with unapplied migrations), `docs/deploy.md`.
- Verify: `uv run pytest apps/health apps/core -q` · `systemd-analyze verify deploy/systemd/*.service` · `uv run gunicorn config.wsgi -c deploy/gunicorn.conf.py --check-config` · manual: `make run` then `curl -fsS localhost:8000/healthz`

**M6 — CI & quality gates**
- Deliverables: `.github/workflows/ci.yml` (setup-uv, Python 3.13, Postgres 16 service; jobs lint/typecheck/test/checks), coverage gate 85% branch, `django_assert_max_num_queries` on every list endpoint, gitleaks in pre-commit, Dependabot/Renovate config for `uv.lock` and actions.
- Verify: `uv run pytest -n auto --cov --cov-branch --cov-fail-under=85` locally · `act` is **not** available (Docker), so validate the workflow with `uvx check-jsonschema --builtin-schema vendor.github-workflows .github/workflows/ci.yml` and a real PR run on a non-main branch (the owner pushes).

**M7 — Docs & DX**
- Deliverables: `README.md` (quickstart in ≤10 commands), `AGENTS.md` for the template, `docs/{adding-an-app,api-conventions,upgrading-to-django-6}.md` (port and trim B's docs), a `bin/new-project` script (or `copier.yml`; Q4) that renames `{{project}}`, plus one example resource (`notes`) showing the services/selectors/BaseREST/factory/test pattern end to end. It's marked for deletion.
- Verify: fresh clone into `$TMPDIR` → follow README → `make ci` green · `rg -i "metaviva|launchpad|peppermint|ticket|fundrais|marketplace" .` returns nothing.

**M8 — Optional modules (one run each, can be parallel)**
- M8a `notifications` (anymail + email log + task) · M8b `files` (port B:media, S3 storage via `STORAGES`) · M8c `payments` (Stripe webhook seam with dedupe, tests using `stripe.Webhook.construct_event` with a test secret).
- Verify per module: `uv run pytest apps/<module> --cov=apps/<module> --cov-fail-under=85` · `makemigrations --check --dry-run` · `check --deploy` still passes · module removable: deleting it from `INSTALLED_APPS` + URLs leaves `make ci` green.

---

## 7. OPEN QUESTIONS (recommended default in **bold**)

1. **Where does the template live and get version control?** B isn't a git repo. Recommend: **`git init` in `~/code/work/django-template`, commit B's current state as a baseline on `main`, do all milestones on `tmpl/*` branches, and set up a private GitHub repo only when you choose to.**
2. **Local Postgres/Redis on this VPS.** Only `postgresql-client-16` is installed; no server, no Redis. Recommend: **install `postgresql-16` (apt, systemd; no Docker) for local tests and dev, skip Redis for now (DB cache fallback), and let CI's Postgres be the source of truth.** Alternative: SQLite for local tests, at the cost of dev/prod parity.
3. **Which optional modules ship in-tree vs as recipes?** Recommend: **`notifications` and `files` in-tree but off by default (commented in `INSTALLED_APPS` with a one-line enable); `payments` and Channels as docs recipes only.**
4. **How are new projects stamped from the template?** Recommend: **a `copier.yml` (copier, run via `uvx copier copy …`)** so projects can later pull template updates. The alternative is a one-shot `bin/new-project` sed script: simpler, but no update path.
5. **Django version policy.** Recommend: **stay on 5.2 LTS until 6.2 LTS (Apr 2027), then move template to Django 6.2 + Python 3.14 and swap `django_tasks` → `django.tasks`.** The alternative, starting on 6.1 now, gets built-in tasks and CSP today but means two upgrades within a year.

---

### Appendix — notes for the Metaviva owner (outside template scope, not acted on)
- Disable or authenticate `/tasks/<name>/` immediately (set `METAVIVA_MODE=web` on public instances, or require an OIDC/shared-secret header) and review logs for `/tasks/` hits.
- Rotate the Slack webhook in `.github/workflows/workflow.yml:5` and move it to a GitHub secret.
- Ensure production sets `SECRET_KEY` (it's currently hardcoded, not env-read: `metaviva/settings.py:25`). Because it's in the repo, sessions, password-reset tokens and signed values in production are forgeable unless an override exists elsewhere.
