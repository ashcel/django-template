"""Sentry seam: does nothing unless ``SENTRY_DSN`` is set.

sentry-sdk 3 removed ``send_default_pii``; do not copy 1.x/2.x init snippets.
"""

import sentry_sdk

from .env import env


def init_sentry(*, environment: str) -> bool:
    """Initialise Sentry when a DSN is configured. Returns whether it was enabled."""
    dsn = env.str("SENTRY_DSN", default="")
    if not dsn:
        return False
    sentry_sdk.init(
        dsn=dsn,
        environment=env.str("SENTRY_ENVIRONMENT", default=environment),
        release=env.str("SENTRY_RELEASE", default="") or None,
        traces_sample_rate=env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.0),
    )
    return True
