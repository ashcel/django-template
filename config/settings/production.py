"""Production: every deployment-specific value comes from the environment.

``SECRET_KEY``, ``ALLOWED_HOSTS`` and ``DATABASE_URL`` have no default, so startup fails
with ``ImproperlyConfigured`` when one is missing.
"""

from .base import *
from .components.cache import cache_from_url
from .components.database import postgres_from_url
from .components.env import env
from .components.logging import configure as configure_logging
from .components.mail import mailers_from_url
from .components.security import TRANSPORT
from .components.sentry import init_sentry
from .components.tasks import DUMMY

DEBUG = False

SECRET_KEY = env.str("SECRET_KEY")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")

DATABASES = {"default": postgres_from_url("DATABASE_URL")}
# Shared across workers. Use CACHE_URL=rediscache://... when Redis is available; the
# database cache needs `manage.py createcachetable` once.
CACHES = cache_from_url(default="dbcache://django_cache")
MAILERS = mailers_from_url(default="smtp://localhost:25")
# No worker ships with the template: tasks are recorded, not run. Swap in a real backend.
TASKS = DUMMY

# Security: HTTPS redirect, secure cookies, HSTS, referrer/COOP/framing headers.
globals().update(TRANSPORT)

# Django does not serve static files with DEBUG off, so WhiteNoise serves STATIC_ROOT.
# It has to sit directly below SecurityMiddleware.
MIDDLEWARE.insert(
    MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,
    "whitenoise.middleware.WhiteNoiseMiddleware",
)
STORAGES["staticfiles"] = {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"}

# S3-compatible object storage, enabled when a bucket is configured (needs django-storages).
AWS_STORAGE_BUCKET_NAME = env.str("AWS_STORAGE_BUCKET_NAME", default="")
if AWS_STORAGE_BUCKET_NAME:
    AWS_ACCESS_KEY_ID = env.str("AWS_ACCESS_KEY_ID", default="")
    AWS_SECRET_ACCESS_KEY = env.str("AWS_SECRET_ACCESS_KEY", default="")
    AWS_S3_REGION_NAME = env.str("AWS_S3_REGION_NAME", default="") or None
    AWS_S3_ENDPOINT_URL = env.str("AWS_S3_ENDPOINT_URL", default="") or None
    AWS_S3_CUSTOM_DOMAIN = env.str("AWS_S3_CUSTOM_DOMAIN", default="") or None
    STORAGES["default"] = {"BACKEND": "storages.backends.s3.S3Storage"}

LOGGING = configure_logging(json_logs=True, level=env.str("LOG_LEVEL", default="INFO"))

init_sentry(environment="production")
