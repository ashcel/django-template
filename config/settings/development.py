"""Local development settings: SQLite, console email, browser reload."""

# flake8: noqa
from importlib.util import find_spec

from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["*"]
CORS_ALLOW_ALL_ORIGINS = True

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# django-browser-reload ships in requirements-dev.txt only. This module still
# gets imported by the package __init__ inside the production image, where that
# dependency is absent — so wire it up only when it is actually installed.
if find_spec("django_browser_reload"):
    INSTALLED_APPS += ["django_browser_reload"]
    MIDDLEWARE += ["django_browser_reload.middleware.BrowserReloadMiddleware"]

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Files are kept on the local filesystem in development.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
