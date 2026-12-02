"""Cache selection through ``CACHE_URL``.

Examples: ``locmemcache://``, ``rediscache://localhost:6379/1``, ``dbcache://django_cache``
(run ``manage.py createcachetable`` once for the database cache).
"""

from typing import Any

from .env import env


def cache_from_url(default: str) -> dict[str, dict[str, Any]]:
    return {"default": env.cache("CACHE_URL", default=default)}
