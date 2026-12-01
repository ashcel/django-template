"""pytest: Postgres through ``DATABASE_URL``, in-memory cache and mail, inline tasks."""

from .base import *
from .components.cache import cache_from_url
from .components.database import postgres_from_url
from .components.env import env
from .components.logging import configure as configure_logging
from .components.rest import REST_FRAMEWORK as _BASE_REST
from .components.tasks import IMMEDIATE

DEBUG = False

# Every optional module that is present is tested, whether or not a deployment enables it. A deleted module
# drops out by itself. ``tests.sample`` holds the model the api/core tests use.
INSTALLED_APPS = [
    *INSTALLED_APPS,
    *(app for app in AVAILABLE_OPTIONAL_APPS if app not in INSTALLED_APPS),
    "tests.sample",
]
SECRET_KEY = "test-secret-key-not-for-deployment"  # noqa: S105
ALLOWED_HOSTS = ["testserver", "localhost"]

# No pool: pytest-django creates and drops a separate test database per run.
DATABASES = {"default": postgres_from_url(default="postgres:///django_template_dev", pool=False)}
CACHES = cache_from_url(default="locmemcache://")
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
TASKS = IMMEDIATE

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

LOGGING = configure_logging(json_logs=False, level=env.str("LOG_LEVEL", default="WARNING"))

# Throttles stay wired but far above anything a test sends; throttle tests lower a scope on purpose.
REST_FRAMEWORK = {
    **_BASE_REST,
    "DEFAULT_THROTTLE_RATES": dict.fromkeys(_BASE_REST["DEFAULT_THROTTLE_RATES"], "100000/min"),
}
OTP_RESEND_COOLDOWN_SECONDS = 0
