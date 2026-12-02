"""Database helpers. Postgres only, configured through ``DATABASE_URL``."""

from typing import Any

from .env import env


def postgres_from_url(var: str = "DATABASE_URL", *, default: str | None = None, pool: bool = True) -> dict[str, Any]:
    """Parse a Postgres URL into a ``DATABASES["default"]`` entry.

    Without a ``default`` the variable is required, so a missing URL fails at startup.
    Connections come from Django's native pool; a pool and ``CONN_MAX_AGE`` are mutually
    exclusive, so persistent connections stay off.
    """
    config: dict[str, Any] = env.db(var) if default is None else env.db(var, default=default)
    if not config["ENGINE"].endswith("postgresql"):
        raise ValueError(f"{var} must be a postgres:// URL, got engine {config['ENGINE']!r}")
    config["ATOMIC_REQUESTS"] = False
    config["CONN_HEALTH_CHECKS"] = True
    if pool:
        config["CONN_MAX_AGE"] = 0
        config.setdefault("OPTIONS", {})["pool"] = {
            "min_size": env.int("DB_POOL_MIN_SIZE", default=2),
            "max_size": env.int("DB_POOL_MAX_SIZE", default=10),
        }
    return config
