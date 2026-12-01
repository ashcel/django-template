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
`AUTHENTICATION_BACKENDS`. The existing `Account` model has a `setup_complete`
flag that gates access — tie social login to set it `True` after first sync.

**Docs:** https://docs.allauth.org/

### Custom User Model
Current template uses Django's built-in `auth.User` + `Account` profile
(OneToOne). For projects that need a single table, switch to
`AbstractUser` before the first migration:

```python
# apps/accounts/models.py
from django.contrib.auth.models import AbstractUser

class User(AbstractUser):
    uid = models.CharField(default=make_object_id, db_index=True, max_length=32)
    display_name = models.CharField(max_length=32, unique=True, null=True)
    ...

# config/settings/base.py
AUTH_USER_MODEL = "accounts.User"
```

**Docs:** https://docs.djangoproject.com/en/5.2/topics/auth/customizing/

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

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
app = Celery("project")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
```

**Docs:** https://docs.celeryq.dev/

---

## Storage & Files

### S3 / Cloud Storage
Uncomment `django-storages[s3]` in `requirements.txt` and set these in
`production.py`:

```python
if os.environ.get("AWS_STORAGE_BUCKET_NAME"):
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    AWS_STORAGE_BUCKET_NAME = os.environ["AWS_STORAGE_BUCKET_NAME"]
    ...
```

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
A starter workflow lives at `.github/workflows/ci.yml`. It runs:

1. Lint (flake8 + isort + black)
2. Check (makemigrations --check --dry-run)
3. Test (pytest with Postgres service)

**Docs:** https://docs.github.com/en/actions

### Sentry error tracking
```bash
pip install sentry-sdk
```

```python
# config/settings/production.py (already has the sentry block)
if os.environ.get("SENTRY_DSN"):
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=os.environ["SENTRY_DSN"],
        integrations=[DjangoIntegration()],
        traces_sample_rate=0.1,
    )
```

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
Already in `requirements-dev.txt`; wired in `development.py`:

```python
if "debug_toolbar" not in INSTALLED_APPS:  # guard against double-add
    INSTALLED_APPS += ["debug_toolbar"]
    MIDDLEWARE += ["debug_toolbar.middleware.DebugToolbarMiddleware"]
```

**Docs:** https://django-debug-toolbar.readthedocs.io/

### Cache
```python
# config/settings/base.py or production.py
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": os.environ.get("REDIS_URL", "redis://localhost:6379/1"),
    }
}
```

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
from django.contrib.auth.models import User

@receiver(post_save, sender=User)
def create_account_profile(sender, instance, created, **kwargs):
    if created:
        Account.objects.create(actor=instance, ...)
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
| Django 5.2 docs | https://docs.djangoproject.com/en/5.2/ |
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
| Postgres with Django | https://docs.djangoproject.com/en/5.2/ref/databases/#postgresql-notes |
