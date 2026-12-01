"""Authentication for the API.

Tokens are issued and verified by ``djangorestframework-simplejwt``. Lifetimes,
rotation and blacklisting live in ``SIMPLE_JWT`` in ``config/settings/base.py``;
the token pair is minted by ``apps.api.methods.get_tokens_for_user``.

Views import ``JWTAuthentication`` from here rather than from the library, so
project-wide auth tweaks (extra claims, device binding, audit logging) have one
obvious home. ``SessionAuthentication`` is re-exported for the same reason —
it's what makes the browsable API usable while developing.
"""

from rest_framework.authentication import SessionAuthentication  # noqa: F401
from rest_framework_simplejwt.authentication import JWTAuthentication as SimpleJWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken


class JWTAuthentication(SimpleJWTAuthentication):
    """Project hook point for simplejwt's bearer-token authentication."""


def token_pair_for_user(user) -> dict:
    """Mint an access/refresh pair. Add custom claims here, once."""
    refresh = RefreshToken.for_user(user)

    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }
