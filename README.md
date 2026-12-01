# Django Project Template

A reusable Django + Django REST Framework starting point: split settings, a
JWT-based account system, base model/serializer/viewset classes so new apps
are mostly boilerplate-free, and a media app with upload validation.

## Features

- **DRF + SimpleJWT authentication** — access/refresh token pairs, rotation
  and blacklisting on refresh, custom `JWTAuthentication` hook point
  (`apps/api/authentication.py`), OTP-gated signup and password reset
  (`apps/api/v1/apis/account.py`).
- **Split settings** — `config/settings/base.py` holds everything shared;
  `development.py` and `production.py` layer environment-specific overrides
  on top, selected at import time by the `DJANGO_ENV` variable (see
  [Settings](#settings) below).
- **Base model/serializer/viewset classes** — `config.models.BaseModel` (uuid
  `uid`, `created_on`/`updated_on`, optional `actor` owner),
  `apps.api.v1.serializers.base.BaseModelSerializer`, and
  `apps.api.base_rest.BaseREST` / `ReadOnlyREST` / `FormBasedREST` so a new
  CRUD endpoint is a handful of lines (see
  [Adding a new app](#adding-a-new-app)).
- **Media app** — `apps/media` models file uploads with type-aware size/
  content-type validation (`apps/media/validators.py`), EXIF-safe image
  saving (`config.models.CustomImageField`), and cached image dimensions.
- **Tailwind theming** — `apps/theme` is wired up as the `django-tailwind`
  app (`TAILWIND_APP_NAME = "theme"` in settings). Its `static/`,
  `static_src/` and `templates/` directories are present but empty in this
  snapshot — run `make tailwind-install` to have django-tailwind populate
  them.
- **Docker** — a multi-stage production image
  (`docker/Dockerfile.prod`, non-root user, `gunicorn` entrypoint) plus a
  root `compose.yaml` that runs it alongside Postgres and Redis.
- **Dev Container** — `.devcontainer/` (its own `Dockerfile` +
  `docker-compose.yml` + `devcontainer.json`) opens the repo in VS Code with
  Postgres/Redis sidecars and the Python/Black/isort/flake8 extensions
  preconfigured.
- **Git hooks** — `bin/pre-commit.sh` (black/isort/flake8 on staged files)
  and `bin/pre-push.sh` (`manage.py check`, a migrations-drift check, the
  test suite), installed with `bin/install-hooks.sh`.
- **Lint/format tooling wired through `make`** — `make lint` (flake8,
  config in `.flake8`) and `make format` / `make format-check` (isort +
  black, config in `pyproject.toml`) — the same commands the git hooks and
  CI would run.
- **Documentation** — `docs/adding-a-new-app.md` (step-by-step, 10 steps
  from scaffold to test) and `docs/extending-the-template.md` (auth,
  async, storage, CI/CD, API versioning, reference links) cover everything
  this template doesn't include out of the box.

## Quick start

```bash
git clone <this-repo> myproject && cd myproject
cp .env.example .env          # then edit .env — see the file for what each var does
make install                  # pip install -r requirements-dev.txt
make migrate
make superuser
make run                      # http://localhost:8000
```

## Project structure

```
.
├── apps/
│   ├── accounts/                  # profile, roles, OTP tokens, social links
│   │   ├── models.py               # Account, AccountRole, AccountSocialLink/Platform, OTPToken
│   │   ├── methods.py              # mark_as_used(otp) — burns an OTP
│   │   ├── admin.py / forms.py / consts.py / tasks.py
│   │   └── migrations/
│   ├── api/                       # DRF plumbing shared by every version
│   │   ├── base_api.py             # BaseAPI / AdminOnlyAPI viewsets
│   │   ├── base_rest.py            # BaseREST / ReadOnlyREST / FormBasedREST
│   │   ├── authentication.py       # JWTAuthentication, token_pair_for_user
│   │   ├── pagination.py           # StandardPagination / LargePagination / TimelinePagination
│   │   ├── permissions.py / filters.py
│   │   ├── methods.py              # OTP + account-creation + log-scrubbing helpers
│   │   ├── tests.py                # BaseREST/ReadOnlyREST plumbing tests
│   │   ├── urls.py                 # mounts each API version — v1/ today, v2/ later
│   │   └── v1/
│   │       ├── urls.py             # the DefaultRouter — register new viewsets here
│   │       ├── tests.py            # the auth flow end to end
│   │       ├── apis/
│   │       │   └── account.py      # AuthAPI, AccountAPI, SocialLinkAPI, SocialPlatformAPI
│   │       └── serializers/
│   │           ├── base.py         # BaseModelSerializer, ForeignField
│   │           └── account.py
│   ├── media/                     # uploads
│   │   ├── models.py                # Media, Image
│   │   └── validators.py            # FileMediaValidator (type + size limits)
│   └── theme/                     # django-tailwind app (see Features above)
│       ├── static/css/              # empty placeholder (populated by `make tailwind-install`)
│       ├── static_src/src/          # empty placeholder
│       └── templates/theme/         # empty placeholder
├── bin/
│   ├── install-hooks.sh            # symlinks the two scripts below into .git/hooks
│   ├── pre-commit.sh                # black --check / isort --check / flake8 on staged .py files
│   └── pre-push.sh                  # manage.py check + makemigrations --check --dry-run + tests
├── config/
│   ├── settings/
│   │   ├── base.py                 # shared settings, every os.environ read lives here (mostly)
│   │   ├── development.py          # SQLite, console email, django_browser_reload
│   │   ├── production.py           # Postgres, S3 storage, Sentry — all from the environment
│   │   └── __init__.py             # picks development vs. production via DJANGO_ENV
│   ├── models.py                   # BaseModel, BaseSharedFieldsModel, CustomImageField
│   ├── exceptions.py               # APIException / APIAccessDenied / APINotFound / APIConflict
│   ├── forms.py                    # BaseModelForm (used by FormBasedREST)
│   ├── middleware.py               # RequestLogMiddleware
│   ├── urls.py                     # mounts admin/ and api/
│   ├── asgi.py / wsgi.py
├── docker/
│   └── Dockerfile.prod             # multi-stage production image (built by compose.yaml)
├── .devcontainer/
│   ├── devcontainer.json
│   ├── docker-compose.yml          # app + db + redis, used only for the dev container
│   └── Dockerfile
├── compose.yaml                    # docker compose: db (postgres) + redis + app
├── .flake8                         # flake8 config used by `make lint`
├── pyproject.toml                  # black / isort / pytest / coverage config
├── requirements.txt                # runtime dependencies
├── requirements-dev.txt            # + testing/lint/dev tooling (-r requirements.txt)
├── .dockerignore / .gitignore
├── manage.py
├── conftest.py                     # pytest fixtures: api_client, user, auth_client
├── .env.example
├── Makefile
└── README.md
```

## Settings

`manage.py`, `config/wsgi.py` and `config/asgi.py` all default
`DJANGO_SETTINGS_MODULE` to `config.settings`. That module
(`config/settings/__init__.py`) does the actual environment switch:

```python
DJANGO_ENV = os.environ.get("DJANGO_ENV", "development").strip().lower()

if DJANGO_ENV in ("production", "prod"):
    from .production import *
else:
    from .development import *
```

So day to day you only ever set **`DJANGO_ENV`** (in `.env` or the shell):

- `DJANGO_ENV=development` (default) → SQLite, console email backend,
  `ALLOWED_HOSTS=["*"]`, `django_browser_reload`.
- `DJANGO_ENV=production` → Postgres from `DB_*`, `SECRET_KEY`/`DB_NAME`/
  `DB_USER`/`DB_PASSWORD` are required (no defaults — a missing var raises a
  `KeyError` at boot), HSTS/SSL-redirect/secure-cookies on, optional S3
  storage and Sentry if their variables are set.

You can also bypass the switch entirely by pointing
`DJANGO_SETTINGS_MODULE` straight at `config.settings.production` — but that
only works as a real environment variable (see the note at the bottom of
`.env.example`), since it's read before `.env` is loaded.

Every setting that comes from the environment, with its default and whether
it's required in production, is documented in **`.env.example`**.

## Auth flow

All endpoints below are mounted under `/api/v1/` by `apps/api/urls.py` and
`apps/api/v1/urls.py`, and work out of the box. Paths and behavior are exactly
what `apps/api/v1/apis/account.py` and `apps/api/v1/serializers/account.py`
implement.

| Method | Path                                   | Auth | Purpose                              |
|--------|-----------------------------------------|------|---------------------------------------|
| POST   | `/api/v1/auth/login/`                  | none | obtain an access/refresh pair         |
| POST   | `/api/v1/auth/refresh/`                | none | rotate the pair                       |
| POST   | `/api/v1/auth/register/`               | none | create an account, mail a signup OTP  |
| POST   | `/api/v1/auth/confirm-signup/`         | none | finish signup with the OTP            |
| POST   | `/api/v1/auth/resend-otp/`             | none | mail a fresh signup OTP               |
| POST   | `/api/v1/auth/request-reset-password/` | none | mail a password-reset OTP             |
| POST   | `/api/v1/auth/confirm-reset-password/` | none | set a new password with the OTP       |
| GET    | `/api/v1/account/me/`                  | JWT  | the caller's profile                  |
| PATCH  | `/api/v1/account/me/`                  | JWT  | update the caller's profile           |
| GET/POST/PATCH/DELETE | `/api/v1/social-links/`     | JWT  | CRUD over the caller's social links   |
| GET    | `/api/v1/social-platforms/`            | none | read-only catalogue of platforms      |

`username` is always an email address — `create_account()` sets
`User.username = User.email` on registration.

**Login** — `POST /api/v1/auth/login/`

```json
// request
{"username": "jane@example.com", "password": "hunter2"}
```
```json
// response 200
{
  "refresh": "eyJhbGciOiJIUzI1NiIs...",
  "access": "eyJhbGciOiJIUzI1NiIs...",
  "account": {
    "id": "3f9c2b1a9e6c4d3fa9b1",
    "display_name": "jdoe",
    "first_name": "Jane",
    "last_name": "Doe",
    "bio": null,
    "avatar": null,
    "is_verified": false,
    "account_role": "user",
    "social_links": []
  }
}
```

Rejected with `403 {"error": "...", "code": "account_incomplete"}` if the
account hasn't finished `confirm-signup` yet (`LoginSerializer.validate`).

**Refresh** — `POST /api/v1/auth/refresh/`

```json
// request
{"refresh": "eyJhbGciOiJIUzI1NiIs..."}
```
```json
// response 200 — a new pair; the old refresh token is blacklisted
{"access": "eyJhbGciOiJIUzI1NiIs...", "refresh": "eyJhbGciOiJIUzI1NiIs..."}
```

**Register** — `POST /api/v1/auth/register/`

```json
// request
{"username": "jane@example.com", "password": "S3cure-Pass!", "first_name": "Jane", "last_name": "Doe"}
```
```json
// response 201
{"success": true}
```

**Confirm signup** — `POST /api/v1/auth/confirm-signup/`

```json
// request
{"username": "jane@example.com", "password": "S3cure-Pass!", "otp": "a1b2c3"}
```
```json
// response 200
{"success": true}
```

**Profile** — `GET /api/v1/account/me/` (requires `Authorization: Bearer <access>`)

```json
// response 200
{
  "id": "3f9c2b1a9e6c4d3fa9b1",
  "display_name": "jdoe",
  "first_name": "Jane",
  "last_name": "Doe",
  "bio": null,
  "avatar": null,
  "is_verified": false,
  "account_role": "user",
  "social_links": [],
  "username": "jane@example.com",
  "email": "jane@example.com"
}
```

`PATCH` to the same path accepts `first_name`, `last_name`, `display_name`,
`bio`, `avatar` (`UpdateAccountSerializer`) and returns the same shape.

Errors across every endpoint come back as `{"error": "<message>", "code":
"<code>"}` with `404`/`403`/`400`/`500` per `BaseAPI.handle_exception`
(`apps/api/base_api.py`).

## Adding a new app

This walkthrough mirrors how `apps/accounts` + `apps/api/v1/apis/account.py`
are built, using the real base classes in this template.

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
       "apps.accounts",
       "apps.api",
       "apps.media",
       "apps.theme",
       "apps.articles",
   ]
   ```

3. **Model** — subclass `config.models.BaseModel` (gives you a public `uid`,
   `created_on`/`updated_on`, and an optional `actor` owner FK):

   ```python
   # apps/articles/models.py
   from django.db import models
   from config.models import BaseModel

   class Article(BaseModel):
       title = models.CharField(max_length=150)
       body = models.TextField()

       def __str__(self):
           return self.title
   ```

4. **Serializer** — subclass `BaseModelSerializer`
   (`apps/api/v1/serializers/base.py`), which already exposes `uid`/
   `created_on`/`updated_on` read-only:

   ```python
   # apps/api/v1/serializers/article.py
   from apps.api.v1.serializers.base import BaseModelSerializer
   from apps.articles.models import Article

   class ArticleSerializer(BaseModelSerializer):
       class Meta(BaseModelSerializer.Meta):
           model = Article
           fields = BaseModelSerializer.Meta.fields + ["title", "body"]
   ```

5. **Viewset** — subclass `BaseREST` (`apps/api/base_rest.py`) for full CRUD,
   or `ReadOnlyREST` for list/retrieve only:

   ```python
   # apps/api/v1/apis/article.py
   from apps.api.base_rest import BaseREST
   from apps.articles.models import Article
   from apps.api.v1.serializers.article import ArticleSerializer

   class ArticleAPI(BaseREST):
       model = Article
       serializer_class = ArticleSerializer
       REQUIRES_AUTH = True
       owner_field = "actor"          # stamped onto request.user on create
       search_fields = ["title"]

       def get_queryset(self):
           return super().get_queryset().filter(actor=self.request.user)
   ```

6. **Wire the router.** Add one line to the `DefaultRouter` in
   `apps/api/v1/urls.py` — that's the whole step:

   ```python
   # apps/api/v1/urls.py
   from apps.api.v1.apis.article import ArticleAPI

   router.register("articles", ArticleAPI, basename="article")
   ```

   `basename` is required: these viewsets build their queryset lazily, so the
   router can't infer one. When v1 has to break, add `apps/api/v2/` and another
   `path()` in `apps/api/urls.py`; existing clients keep working.

   Every viewset here is a plain `GenericViewSet`, so this is standard
   `DefaultRouter` usage — the custom `@action` methods on `AuthAPI`/
   `AccountAPI` are exactly why the resulting paths match the
   [Auth flow](#auth-flow) table above.

7. **Migrate**:

   ```bash
   make makemigrations
   make migrate
   ```

## Docker / devcontainer usage

**Docker Compose** (`compose.yaml`, repo root) brings up three services:
`db` (`postgres:16-alpine`), `redis` (`redis:7-alpine`), and `app` — built
from `docker/Dockerfile.prod`, a multi-stage image that runs
`collectstatic` at build time and serves the app with `gunicorn` as a
non-root user. `app` reads its environment from `.env` plus a few
compose-supplied overrides (`DJANGO_SETTINGS_MODULE=config.settings.production`,
`DB_HOST=db`, `REDIS_URL=redis://redis:6379/0`), and waits on `db`/`redis`
healthchecks before starting.

```bash
cp .env.example .env   # POSTGRES_DB/POSTGRES_USER/POSTGRES_PASSWORD default to "app"
make docker-build
make docker-up          # app on http://localhost:8000
make docker-down
```

**Dev Container** (`.devcontainer/`) is a separate stack for local VS Code
development — its own `docker-compose.yml` (app + db + redis, workspace
mounted at `/workspace`) and `Dockerfile` (based on
`mcr.microsoft.com/devcontainers/python:0-3.11`). Opening the repo in VS
Code with the Dev Containers extension runs
`pip install -r requirements.txt -r requirements-dev.txt`
(`postCreateCommand` in `devcontainer.json`) and forwards ports 8000, 5432
and 6379. From there, `make migrate`, `make run`, `make test`, etc. all work
exactly as they would on the host.

**Git hooks** — run once per clone to wire up local checks:

```bash
./bin/install-hooks.sh
```

This symlinks `bin/pre-commit.sh` (black/isort/flake8 against staged `.py`
files) and `bin/pre-push.sh` (`manage.py check`, a
`makemigrations --check --dry-run` drift check, then the test suite) into
`.git/hooks/`.

## Make target reference

| Target             | Does |
|---------------------|------|
| `help` (default)    | List all targets with their description |
| `install`           | `pip install -r requirements-dev.txt` |
| `install-prod`      | `pip install -r requirements.txt` |
| `migrate`           | Apply database migrations |
| `makemigrations`    | Create new migrations from model changes |
| `superuser`         | `manage.py createsuperuser` |
| `run`               | `manage.py runserver` with development settings |
| `shell`             | `manage.py shell` |
| `test`              | Run the test suite with `pytest` |
| `test-cov`          | `pytest` with a coverage report |
| `lint`               | `flake8` over `apps` and `config` |
| `format`             | `isort` + `black` over `apps` and `config` |
| `format-check`      | Same as `format`, but check-only (CI-friendly) |
| `check`             | `manage.py check` |
| `collectstatic`     | `manage.py collectstatic --noinput` |
| `tailwind-install`  | `manage.py tailwind install` |
| `tailwind-start`    | `manage.py tailwind start` (watcher) |
| `tailwind-build`    | `manage.py tailwind build` (minified, for production) |
| `clean`             | Remove `*.pyc`, `__pycache__`, coverage artifacts |
| `docker-build`      | Build the `compose.yaml` images (`docker/Dockerfile.prod`) |
| `docker-up`         | Start db + redis + app (detached) |
| `docker-down`       | Stop the docker compose stack |

Override `PYTHON` or `DJANGO_SETTINGS_MODULE` inline if needed, e.g.:

```bash
make run PYTHON=python3.12
DJANGO_SETTINGS_MODULE=config.settings.production make check
```
