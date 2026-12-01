# Extending the Template

What you can add to this template beyond the basic CRUD pattern, ordered from
most common to advanced.

---

## Authentication & Users

### OAuth / Social Login
Add `django-allauth` or `social-auth-app-django` for Google/GitHub login.

```bash
pip install django-allauth
```

Configuration goes in `config/settings/base.py` under `THIRD_PARTY_APPS` and
`AUTHENTICATION_BACKENDS`. Tie a successful social login to `User.email_verified_at` so
`IsEmailVerified` keeps working.

**Docs:** https://docs.allauth.org/

### Custom User Model
The template ships one: `apps.accounts.User` (`AUTH_USER_MODEL`), email login, no `username`. Add profile
fields to it directly. Roles are Django `Group`s plus permissions (`apps.api.permissions.HasModelPerm`).
Changing `AUTH_USER_MODEL` after the first applied migration is painful, so settle the fields before you
apply anything.

**Docs:** https://docs.djangoproject.com/en/6.1/topics/auth/customizing/

### API Key auth (third-party / machine-to-machine)
Add a second authentication class for service accounts:

```python
# apps/api/authentication.py
class APIKeyAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        key = request.META.get("HTTP_X_API_KEY")
        if not key:
            return None
        # validate against ApiKey model...
        return user, key
```

Then use DRF's `DEFAULT_AUTHENTICATION_CLASSES` or set `authentication_classes`
per-viewset.

---

## Async / Real-time

### Channels + WebSocket
Template already includes ASGI config (`config/asgi.py`). Add channels:

```bash
pip install channels channels-redis daphne
```

Add `"daphne"` to the top of `INSTALLED_APPS` (before `django.contrib.admin`),
then create consumers in your app:

```python
# apps/chat/consumers.py
import json
from channels.generic.websocket import AsyncWebsocketConsumer


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
```

**Docs:** https://channels.readthedocs.io/

### Celery / Background Tasks
```bash
pip install celery[redis]
```

```python
# config/celery.py
import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")
app = Celery("project")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
```

**Docs:** https://docs.celeryq.dev/

---

## Storage & Files

### S3 / Cloud Storage
Add `django-storages[s3]` with `uv add`, then set `AWS_STORAGE_BUCKET_NAME` (plus the other
`AWS_*` variables in `.env.example`). `production.py` switches the default storage to
`storages.backends.s3.S3Storage` when the bucket is set; no code change needed.

**Docs:** https://django-storages.readthedocs.io/

### Upload presets
The `media` app (`apps/media/validators.py`) has `FileMediaValidator` that
checks file type + size. Add presets for different content types:

```python
AVATAR_VALIDATOR = FileMediaValidator(
    content_types=["image/jpeg", "image/png", "image/webp"],
    max_size=2 * 1024 * 1024,  # 2MB
    error_code="invalid_avatar",
)
```

---

## DevOps & CI/CD

### GitHub Actions
`.github/workflows/ci.yml` runs on every pull request and on pushes to `main`. Jobs, all parallel:

1. `lint`: `make lint` (ruff check + format check)
2. `typecheck`: `make typecheck` (mypy + django-stubs)
3. `secrets`: gitleaks over the full git history
4. `test`: `make cov` against a Postgres 16 service (parallel pytest, 85% branch-coverage gate)
5. `checks`: `make check`, `make schema` (migration drift, OpenAPI), and `check --deploy --fail-level WARNING` on production settings
6. `docker`: builds the production image without pushing it

Validate the workflow offline (`act` needs a container runtime, which this server does not have):

```bash
uvx check-jsonschema --builtin-schema vendor.github-workflows .github/workflows/ci.yml
uvx check-jsonschema --builtin-schema vendor.dependabot .github/dependabot.yml
```

`.github/dependabot.yml` keeps `uv.lock`, the workflow actions and the Dockerfile base images current
(weekly, minor and patch updates grouped). Action versions are major tags; Dependabot proposes bumps.

Secret scanning also runs locally through the `gitleaks` pre-commit hook; `.gitleaks.toml` extends the
default rules and allowlists the truncated JWT placeholder used in the docs.

**Docs:** https://docs.github.com/en/actions

### Sentry error tracking
Already wired and inert: `config/settings/components/sentry.py` calls `sentry_sdk.init`
from `production.py` only when `SENTRY_DSN` is set. Tune `SENTRY_ENVIRONMENT`, `SENTRY_RELEASE`
and `SENTRY_TRACES_SAMPLE_RATE` in the environment. sentry-sdk 3 dropped options such as
`send_default_pii`; do not copy 1.x/2.x init snippets.

---

## API Extensions

### OpenAPI / Swagger docs
```bash
pip install drf-spectacular
```

```python
# config/settings/base.py
INSTALLED_APPS += ["drf_spectacular"]

REST_FRAMEWORK["DEFAULT_SCHEMA_CLASS"] = "drf_spectacular.openapi.AutoSchema"

SPECTACULAR_SETTINGS = {
    "TITLE": "Your API",
    "VERSION": "1.0.0",
}
```

**Docs:** https://drf-spectacular.readthedocs.io/

### Versioning (v1 → v2)
Already set up — just add `apps/api/v2/` with the new logic:

```
apps/api/
├── urls.py       # path("v1/", include("apps.api.v1.urls")),
│                 # path("v2/", include("apps.api.v2.urls")),
├── v1/
└── v2/           # create when needed
```

Old clients keep hitting `/api/v1/` while new ones use `/api/v2/`.

### Rate limiting
```bash
pip install django-ratelimit
```

```python
# apps/api/decorators.py
from django_ratelimit.decorators import ratelimit

ratelimit(key="ip", rate="5/m", method="POST")
```

**Docs:** https://django-ratelimit.readthedocs.io/

### Throttling (DRF built-in)
```python
# config/settings/base.py
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = [
    "rest_framework.throttling.AnonRateThrottle",
    "rest_framework.throttling.UserRateThrottle",
]
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    "anon": "100/day",
    "user": "1000/day",
}
```

---

## Django-specific

### Debug Toolbar
Not in the M1 dev group; wired in `local.py`:

```python
if "debug_toolbar" not in INSTALLED_APPS:  # guard against double-add
    INSTALLED_APPS += ["debug_toolbar"]
    MIDDLEWARE += ["debug_toolbar.middleware.DebugToolbarMiddleware"]
```

**Docs:** https://django-debug-toolbar.readthedocs.io/

### Cache
Set `CACHE_URL` (django-environ syntax): `rediscache://localhost:6379/1` for Redis,
`dbcache://django_cache` (then `manage.py createcachetable`) or `locmemcache://`.
Throttle counters must be shared across gunicorn workers, so avoid locmem in production.

### Admin theming
```bash
pip install django-grappelli  # or django-admin-interface / django-jazzmin
```

---

## General architecture patterns

### Modular monolith
Keep all apps under `apps/`. When an app grows too large, split it:

```
apps/
├── billing/
│   ├── models.py      # Invoice, PaymentMethod, Subscription
│   ├── methods.py     # charge(), refund(), webhook_handler()
│   └── tasks.py       # retry_failed_payments, expire_subscriptions
├── billing_admin/     # separate app for admin-specific views
└── billing_api/       # separate app for API endpoints
```

### Service layer
For complex business logic that doesn't belong in views, forms, or models:

```python
# apps/articles/services.py
from dataclasses import dataclass


@dataclass
class PublishArticleInput:
    article_id: str
    user_id: int


class ArticleService:
    @staticmethod
    def publish(input: PublishArticleInput):
        # validation, state checks, side effects...
        pass
```

### Signals
```python
# apps/accounts/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.accounts.models import User

@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance, ...)
```

Wire in `apps.py`:

```python
class AccountsConfig(AppConfig):
    ...

    def ready(self):
        import apps.accounts.signals  # noqa
```

---

## Reference links

| Topic | URL |
|-------|-----|
| Django 6.1 docs | https://docs.djangoproject.com/en/6.1/ |
| DRF 3.17 | https://www.django-rest-framework.org/ |
| SimpleJWT | https://django-rest-framework-simplejwt.readthedocs.io/ |
| django-filter | https://django-filter.readthedocs.io/ |
| django-tailwind | https://django-tailwind.readthedocs.io/ |
| django-cors-headers | https://github.com/adamchainz/django-cors-headers |
| django-extensions | https://django-extensions.readthedocs.io/ |
| pydantic (validation) | https://docs.pydantic.dev/ |
| pytest-django | https://pytest-django.readthedocs.io/ |
| factory-boy | https://factoryboy.readthedocs.io/ |
| Channels | https://channels.readthedocs.io/ |
| Celery | https://docs.celeryq.dev/ |
| drf-spectacular | https://drf-spectacular.readthedocs.io/ |
| Sentry | https://docs.sentry.io/platforms/python/integrations/django/ |
| django-storages | https://django-storages.readthedocs.io/ |
| django-allauth | https://docs.allauth.org/ |
| Whitenoise (static) | https://whitenoise.readthedocs.io/ |
| Gunicorn | https://docs.gunicorn.org/ |
| Postgres with Django | https://docs.djangoproject.com/en/6.1/ref/databases/#postgresql-notes |

---

## Dependency compatibility notes

- **drf-spectacular 0.30.0** is the newest release on PyPI (checked 2026-12-01). Its classifiers list
  Django up to 6.0, not 6.1, so there is no declared support. It was verified at runtime on Django 6.1.3
  with DRF 3.18.3: `manage.py spectacular --validate --fail-on-warn` passes, `apps/api/tests/
  test_auth_and_schema.py` generates a warning-free schema from real `BaseREST`/`ReadOnlyREST` viewsets, and
  Swagger UI renders. Re-run those after each Django or DRF bump. It generates OpenAPI 3.0.3; set
  `SPECTACULAR_SETTINGS["OAS_VERSION"]` to move to 3.1.
- **Generic subscripts** such as `ModelSerializer[Foo]` or `GenericViewSet[Foo]` are stub-only, not
  subscriptable at runtime on these versions, so the template uses the bare classes.
