"""Settings entrypoint.

``DJANGO_SETTINGS_MODULE`` defaults to ``config.settings`` (see ``manage.py``),
which loads ``base`` plus the environment specific module selected by the
``DJANGO_ENV`` environment variable:

    DJANGO_ENV=development   -> config.settings.development (default)
    DJANGO_ENV=production    -> config.settings.production

Pointing ``DJANGO_SETTINGS_MODULE`` straight at ``config.settings.production``
works too and bypasses the detection below.
"""

import os

from .base import *

DJANGO_ENV = os.environ.get("DJANGO_ENV", "development").strip().lower()

if DJANGO_ENV in ("production", "prod"):
    from .production import *
else:
    from .development import *
