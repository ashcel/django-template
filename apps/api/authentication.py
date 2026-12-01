"""Authentication for the API.

Tokens are issued and verified by ``djangorestframework-simplejwt``. Lifetimes, rotation and
blacklisting live in ``SIMPLE_JWT`` in ``config/settings/base.py``.

Import ``JWTAuthentication`` from here rather than from the library, so project-wide auth tweaks
(extra claims, device binding, audit logging) have one obvious home.
"""

from typing import Any

from rest_framework_simplejwt.authentication import JWTAuthentication as SimpleJWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User


class JWTAuthentication(SimpleJWTAuthentication):
    """Bearer-token auth that also records ``last_seen_at`` (at most once per 5 minutes)."""

    def authenticate(self, request: Any) -> tuple[Any, Any] | None:
        result = super().authenticate(request)
        if result is not None:
            user = result[0]
            if isinstance(user, User):
                from apps.accounts.services import touch_last_seen

                touch_last_seen(user)
        return result


def token_pair_for_user(user: User) -> dict[str, str]:
    """Mint an access/refresh pair. Add custom claims here, once."""
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}
