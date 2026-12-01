"""Developer machine: DEBUG on, console mail, inline tasks, readable logs."""

from .base import *
from .components.cache import cache_from_url
from .components.database import postgres_from_url
from .components.env import env
from .components.logging import configure as configure_logging
from .components.mail import mailers_from_url
from .components.tasks import IMMEDIATE

DEBUG = env.bool("DEBUG", default=True)
SECRET_KEY = env.str("SECRET_KEY", default="django-insecure-local-only-not-for-deployment")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["*"])
INTERNAL_IPS = env.list("INTERNAL_IPS", default=["127.0.0.1"])

DATABASES = {"default": postgres_from_url(default="postgres:///django_template_dev")}
CACHES = cache_from_url(default="locmemcache://")
MAILERS = mailers_from_url(default="consolemail://")
TASKS = IMMEDIATE

CORS_ALLOW_ALL_ORIGINS = True

LOGGING = configure_logging(json_logs=False, level=env.str("LOG_LEVEL", default="INFO"))
