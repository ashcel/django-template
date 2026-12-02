# Django Project Template

A reusable Django + Django REST Framework starting point: split settings, an email-login
`User`, base model/serializer/viewset classes so new apps are mostly boilerplate-free, a single
error envelope, an OpenAPI schema and a media app with upload validation.

## Features

- **Custom `User`** (`apps/accounts`) — email is the login (`USERNAME_FIELD`, unique
  case-insensitively), no `username`, plus `display_name`, `email_verified_at` and `last_seen_at`
  (written at most once per 5 minutes, cache-guarded). Roles are Django `Group`s and permissions.
  Auth flows live in `apps.accounts`: `POST /api/v1/auth/{register,verify-email,resend-otp,login,refresh,logout,password-reset,password-reset/confirm}/` and `GET/PATCH /api/v1/me/`. Codes are 6 digits (CSPRNG), stored as an HMAC, locked after 5 misses, expire after `OTP_EXPIRY_MINUTES`; responses never reveal whether an email is registered; the endpoints are throttled per scope.
- **DRF + SimpleJWT** — `apps.api.authentication.JWTAuthentication` is the project hook point;
  `DEFAULT_PERMISSION_CLASSES` is `IsAuthenticated`, so a public endpoint opts out with
  `permission_classes = [AllowAny]`.
- **Split settings** — `config/settings/base.py` holds everything shared;
  `local.py`, `test.py` and `production.py` layer environment-specific values
  on top, selected by `DJANGO_SETTINGS_MODULE`. django-environ, Postgres via
  `DATABASE_URL`, `CACHE_URL`, Django 6 `MAILERS`, built-in CSP, structlog and
  an inert Sentry seam (see [Settings](#settings) below).
- **`apps/core`** — abstract `TimeStampedModel`, `PublicIdModel`, `BaseModel` and `OwnedModel`;
  domain exceptions plus the DRF exception handler (the error envelope); `PublicIdRelatedField`
  and `BaseModelSerializer`; a structlog processor that masks credentials.
- **`apps/api`** — `BaseREST` / `ReadOnlyREST` (rows addressed by `public_id`), permissions,
  pagination, django-filter helpers and the drf-spectacular wiring (`/api/schema/`, `/api/docs/`).
- **Optional modules** (off by default, `OPTIONAL_APPS=apps.notifications,apps.media`, see
  [`docs/optional-modules.md`](docs/optional-modules.md)) — `apps/notifications` (email via `MAILERS`, delivery log and
  task) and `apps/media` (typed upload API with content sniffing, thumbnails, optional S3 storage).
- **Tooling** — uv (`pyproject.toml` + `uv.lock`, Python 3.13), ruff
  (lint + format), mypy with django-stubs, pytest (xdist, 85% branch-coverage gate), GitHub
  Actions CI, Dependabot, and a `pre-commit` config (ruff, mypy, gitleaks). `make help` lists the entry points.
- **Example resource** — `apps/notes` shows models, selectors, services, `BaseREST`, filters, factory and tests end
  to end. It is meant to be deleted: `docs/example-notes.md`.
- **Documentation** — [`docs/optional-modules.md`](docs/optional-modules.md), [`docs/new-project.md`](docs/new-project.md) (copier), [`docs/adding-a-new-app.md`](docs/adding-a-new-app.md),
  [`docs/api-conventions.md`](docs/api-conventions.md), [`docs/example-notes.md`](docs/example-notes.md),
  [`docs/extending-the-template.md`](docs/extending-the-template.md), [`docs/upgrading-to-django-6.md`](docs/upgrading-to-django-6.md),
  deploy guides, and recipes for [Stripe webhooks](docs/recipe-stripe-webhooks.md) and [Channels](docs/recipe-channels.md).

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/), PostgreSQL 15+ running locally (peer auth as your user).

```bash
uvx copier copy --trust /path/to/django-template ~/code/work/myproject   # stamp (see docs/new-project.md)
cd ~/code/work/myproject
cp .env.example .env && chmod 600 .env     # then edit; every variable is documented in the file
make install                               # uv sync --frozen
createdb myproject_dev                     # DATABASE_URL defaults to postgres:///<slug_with_underscores>_dev
# apply the schema yourself with manage.py (no make target by design; agents and CI never do it)
make run                                   # http://localhost:8000  (docs: /api/docs/)
make ci                                    # lint, typecheck, checks, schema, tests + 85% coverage gate
```

Working on the template itself: clone it, skip the first two lines, and use `django_template_dev` as the database.

## Project structure

```
.
├── apps/
│   ├── core/                      # no tables: shared building blocks
│   │   ├── models.py               # TimeStampedModel, PublicIdModel, BaseModel, OwnedModel
│   │   ├── exceptions.py           # NotFound/Forbidden/Conflict/BusinessRuleError + DRF handler
│   │   ├── serializers.py          # PublicIdRelatedField, BaseModelSerializer
│   │   ├── redaction.py            # structlog processor that masks credentials
│   │   └── tests/
│   ├── accounts/                  # custom User
│   │   ├── models.py               # User, UserManager
│   │   ├── services.py             # touch_last_seen
│   │   ├── admin.py
│   │   ├── migrations/
│   │   └── tests/                  # factories.py (UserFactory), test_models.py
│   ├── api/                       # DRF plumbing shared by every version
│   │   ├── base_rest.py            # BaseREST / ReadOnlyREST
│   │   ├── authentication.py       # JWTAuthentication, token_pair_for_user
│   │   ├── pagination.py           # StandardPagination / TimelinePagination
│   │   ├── permissions.py          # IsOwner, IsOwnerOrReadOnly, IsAdminOrReadOnly, IsEmailVerified, HasModelPerm, SchemaAccess
│   │   ├── filters.py              # SelfOwnedFilter, BaseOwnerFilterSet
│   │   ├── schema.py               # spectacular extensions: bearer scheme, ErrorEnvelope
│   │   ├── urls.py                 # /api/schema/, /api/docs/, mounts each API version
│   │   ├── v1/urls.py              # the router: register new viewsets here
│   │   └── tests/                  # urls.py is a throwaway URLconf over tests.sample.Item
│   ├── notes/                     # example resource (selectors, services, BaseREST); delete per docs/example-notes.md
│   ├── health/                    # /healthz (liveness) and /readyz (db, cache, migrations; 503 on failure)
│   ├── media/                     # optional: uploads (models, validators, services, /api/v1/media/)
│   └── notifications/             # optional: EmailLog, send_email, delivery task
├── config/
│   ├── settings/
│   │   ├── base.py                 # shared settings: apps, middleware, CSP, CORS/CSRF lists
│   │   ├── local.py                # DEBUG, Postgres dev DB, console mail, readable logs
│   │   ├── test.py                 # pytest: Postgres, locmem mail/cache, MD5 hasher
│   │   ├── production.py           # no defaults for SECRET_KEY/ALLOWED_HOSTS/DATABASE_URL, security block
│   │   └── components/             # env, database, cache, mail, rest, tasks, security, logging, sentry
│   ├── urls.py                     # mounts admin/ and api/
│   └── asgi.py / wsgi.py
├── deploy/                         # gunicorn.conf.py, systemd/ units + timer, deploy.sh, healthcheck.py
├── Dockerfile  compose.yaml  .dockerignore   # production container artifacts (never run on the dev server)
├── tests/                          # cross-app tests: settings contract, fetch mode
├── conftest.py                     # fixtures: fetch_raise (autouse), api_client, user, auth_client
├── pyproject.toml                  # deps, ruff, mypy, pytest, coverage config
├── uv.lock  .python-version        # locked deps, Python 3.13
├── .github/                        # workflows/ci.yml, dependabot.yml
├── .pre-commit-config.yaml  .gitleaks.toml  .gitignore  .env.example
├── copier.yml  .copier/            # stamping a new project (docs/new-project.md)
├── Makefile  manage.py
└── README.md
```

## Settings

One selector: `DJANGO_SETTINGS_MODULE`. `manage.py` defaults to
`config.settings.local`, pytest pins `config.settings.test`, and
`config/wsgi.py` / `config/asgi.py` default to `config.settings.production`.
There is no `DJANGO_ENV` switch.

| Module | Database | Cache | Mail (`MAILERS`) | Tasks | Logs |
|---|---|---|---|---|---|
| `local` | `DATABASE_URL`, default `postgres:///django_template_dev` | `CACHE_URL`, default locmem | `MAILER_URL`, default console | Immediate | console |
| `test` | same, no pool | locmem | locmem | Immediate | console, WARNING |
| `production` | `DATABASE_URL` (required), native pool | `CACHE_URL`, default `dbcache://django_cache` | `MAILER_URL`, default `smtp://localhost:25` | Dummy (no worker ships) | JSON to stdout |

- `production` requires `SECRET_KEY`, `ALLOWED_HOSTS` and `DATABASE_URL`; a missing
  one raises `ImproperlyConfigured` at import (`tests/test_settings.py`).
- Security block (HTTPS redirect, secure cookies, HSTS, referrer/COOP/framing headers) and the
  built-in CSP (`SECURE_CSP`) live in `components/security.py`. `check --deploy --fail-level WARNING`
  passes with a real-length key (see Verification in `AGENTS.md`).
- `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` are separate lists. Only `local` allows every origin.
- Email uses Django 6's `MAILERS`, built from `MAILER_URL`; the legacy `EMAIL_*` settings are not used.
- Sentry initialises only when `SENTRY_DSN` is set (sentry-sdk 3).
- Tests run in Django's `FETCH_RAISE` fetch mode (autouse `fetch_raise` fixture in `conftest.py`), so
  a lazy related load raises `FieldFetchBlocked` instead of silently becoming an N+1. Opt a test out with
  `@pytest.mark.lazy_fetch`.

- Tasks use Django 6's built-in `django.tasks`: inline in local/test, `DummyBackend` in production (no worker
  ships; see `docs/deploy-systemd.md`). `apps.core.tasks.retry_on` wraps a task function with retries.
- Housekeeping: `manage.py cleanup_auth_tokens` (daily via `deploy/systemd/django-template-cleanup.timer`).

## Deploy

- Dev server: systemd + gunicorn + Caddy, `make deploy` (refuses while migrations are unapplied): `docs/deploy-systemd.md`.
- Production containers: `Dockerfile`, `compose.yaml` (web + postgres + redis): `docs/deploy-docker.md`.

Every variable, its default and whether production requires it is in **`.env.example`**.
Local database: `createdb django_template_dev`, then apply the schema yourself with `manage.py`.

## API conventions

URLs, `public_id` addressing, permissions, the error envelope, list parameters and OpenAPI: [`docs/api-conventions.md`](docs/api-conventions.md).

## Adding a new app

This walkthrough uses the real base classes in this template.

1. **Scaffold the app** into `apps/`:

   ```bash
   python manage.py startapp articles apps/articles
   ```

   Give it an explicit `name`/`label` like the existing apps do
   (`apps/api/apps.py`):

   ```python
   # apps/articles/apps.py
   from django.apps import AppConfig


   class ArticlesConfig(AppConfig):
       default_auto_field = "django.db.models.BigAutoField"
       name = "apps.articles"
       label = "articles"
   ```

2. **Register it** in `LOCAL_APPS` (`config/settings/base.py`):

   ```python
   LOCAL_APPS = [
       "apps.core",
       "apps.accounts",
       "apps.api",
       "apps.articles",
   ]
   ```

3. **Model** — subclass `apps.core.models.BaseModel` (public `public_id`, `created_at`/`updated_at`)
   and add `OwnedModel` when rows belong to a user:

   ```python
   # apps/articles/models.py
   from django.db import models

   from apps.core.models import BaseModel, OwnedModel


   class Article(BaseModel, OwnedModel):
       title = models.CharField(max_length=150)
       body = models.TextField()

       def __str__(self) -> str:
           return self.title
   ```

4. **Serializer** — subclass `apps.core.serializers.BaseModelSerializer`, which exposes `public_id`/
   `created_at`/`updated_at` read-only:

   ```python
   # apps/articles/api/serializers.py
   from apps.articles.models import Article
   from apps.core.serializers import BaseModelSerializer


   class ArticleSerializer(BaseModelSerializer):
       class Meta(BaseModelSerializer.Meta):
           model = Article
           fields = [*BaseModelSerializer.Meta.fields, "title", "body"]
   ```

5. **Viewset** — subclass `BaseREST` (`apps/api/base_rest.py`) for full CRUD, or `ReadOnlyREST` for
   list/retrieve only. Authentication is the default; there is no flag to set:

   ```python
   # apps/articles/api/views.py
   from apps.api.base_rest import BaseREST
   from apps.api.permissions import IsOwner
   from apps.articles.models import Article
   from apps.articles.api.serializers import ArticleSerializer


   class ArticleAPI(BaseREST):
       model = Article
       serializer_class = ArticleSerializer
       owner_field = "owner"  # stamped onto request.user on create
       search_fields = ["title"]
       permission_classes = [*BaseREST.permission_classes, IsOwner]

       def get_queryset(self):
           if getattr(self, "swagger_fake_view", False):  # schema generation has no real user
               return Article.objects.none()
           return Article.objects.filter(owner=self.request.user).select_related("owner")
   ```

6. **Wire the router.** Add one line to the router in `apps/api/v1/urls.py`:

   ```python
   # apps/api/v1/urls.py
   from apps.articles.api.views import ArticleAPI

   router.register("articles", ArticleAPI, basename="article")
   ```

   `basename` is required: these viewsets build their queryset lazily, so the router can't infer one.
   When v1 has to break, add `apps/api/v2/` and another `path()` in `apps/api/urls.py`.

7. **Generate the migration** (applying it is a deliberate manual step):

   ```bash
   uv run python manage.py makemigrations articles
   ```

8. **Test it** — copy `apps/api/tests/` (a throwaway URLconf plus `@pytest.mark.urls(...)` tests). The
   `fetch_raise` default will fail any serializer that lazily loads a relation, and
   `uv run python manage.py spectacular --validate --fail-on-warn` keeps the schema honest.

## Make target reference

| Target      | Does |
|-------------|------|
| `help` (default) | List all targets with their description |
| `install`   | `uv sync --frozen` |
| `run`       | `manage.py runserver` |
| `test`      | `pytest` |
| `cov`       | `pytest -n auto --cov --cov-branch --cov-fail-under=85` |
| `lint`      | `ruff check` + `ruff format --check` |
| `fmt`       | `ruff check --fix` + `ruff format` |
| `typecheck` | `mypy .` |
| `check`     | `manage.py check` |
| `schema`    | `makemigrations --check --dry-run` (no drift) + `spectacular --validate --fail-on-warn` |
| `ci`        | install, lint, typecheck, check, schema, cov |

Schema changes are applied by hand with `manage.py`; there is deliberately no
make target for it. Git hooks: `uv run pre-commit install`.
