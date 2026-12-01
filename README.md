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
  `local.py`, `test.py` and `production.py` layer environment-specific values
  on top, selected by `DJANGO_SETTINGS_MODULE`. django-environ, Postgres via
  `DATABASE_URL`, `CACHE_URL`, Django 6 `MAILERS`, built-in CSP, structlog and
  an inert Sentry seam (see [Settings](#settings) below).
- **Base model/serializer/viewset classes** — `config.models.BaseModel` (uuid
  `uid`, `created_on`/`updated_on`, optional `actor` owner),
  `apps.api.v1.serializers.base.BaseModelSerializer`, and
  `apps.api.base_rest.BaseREST` / `ReadOnlyREST` / `FormBasedREST` so a new
  CRUD endpoint is a handful of lines (see
  [Adding a new app](#adding-a-new-app)).
- **Media app** — `apps/media` models file uploads with type-aware size/
  content-type validation (`apps/media/validators.py`), EXIF-safe image
  saving (`config.models.CustomImageField`), and cached image dimensions.
- **Tooling** — uv (`pyproject.toml` + `uv.lock`, Python 3.13), ruff
  (lint + format), mypy with django-stubs, pytest, and a `pre-commit`
  config. `make help` lists the entry points.
- **Documentation** — `docs/adding-a-new-app.md` (step-by-step, 10 steps
  from scaffold to test) and `docs/extending-the-template.md` (auth,
  async, storage, CI/CD, API versioning, reference links) cover everything
  this template doesn't include out of the box.

## Quick start

```bash
git clone <this-repo> myproject && cd myproject
cp .env.example .env          # then edit .env — see the file for what each var does
make install                  # uv sync --frozen
createdb django_template_dev  # local Postgres, DATABASE_URL defaults to postgres:///django_template_dev
# apply the schema yourself with manage.py (no make target by design)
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
├── config/
│   ├── settings/
│   │   ├── base.py                 # shared settings: apps, middleware, DRF, CSP, CORS/CSRF lists
│   │   ├── local.py                # DEBUG, Postgres dev DB, console mail, readable logs
│   │   ├── test.py                 # pytest: Postgres, locmem mail/cache, MD5 hasher
│   │   ├── production.py           # no defaults for SECRET_KEY/ALLOWED_HOSTS/DATABASE_URL, security block
│   │   └── components/             # env, database, cache, mail, tasks, security, logging, sentry
│   ├── models.py                   # BaseModel, BaseSharedFieldsModel, CustomImageField
│   ├── exceptions.py               # APIException / APIAccessDenied / APINotFound / APIConflict
│   ├── forms.py                    # BaseModelForm (used by FormBasedREST)
│   ├── urls.py                     # mounts admin/ and api/
│   ├── asgi.py / wsgi.py
├── pyproject.toml                  # deps, ruff, mypy, pytest, coverage config
├── uv.lock  .python-version        # locked deps, Python 3.13
├── .pre-commit-config.yaml
├── .gitignore
├── Makefile
├── manage.py
├── conftest.py                     # pytest fixtures: api_client, user, auth_client
├── .env.example
├── Makefile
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
- Tests can opt into Django's `FETCH_RAISE` with the `fetch_raise` fixture; it becomes the default
  once M3 rewrites the legacy auth layer that still lazy-loads `request.user.account`.

Every variable, its default and whether production requires it is in **`.env.example`**.
Local database: `createdb django_template_dev`, then apply the schema yourself with `manage.py`.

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
       owner_field = "actor"  # stamped onto request.user on create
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

## Make target reference

| Target      | Does |
|-------------|------|
| `help` (default) | List all targets with their description |
| `install`   | `uv sync --frozen` |
| `run`       | `manage.py runserver` |
| `test`      | `pytest` |
| `lint`      | `ruff check` + `ruff format --check` |
| `fmt`       | `ruff check --fix` + `ruff format` |
| `typecheck` | `mypy .` |
| `check`     | `manage.py check` |
| `ci`        | install, lint, typecheck, check, test |

Schema changes are applied by hand with `manage.py`; there is deliberately no
make target for it. Git hooks: `uv run pre-commit install`.
