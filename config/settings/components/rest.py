"""Django REST framework and drf-spectacular."""

from typing import Any

from .env import env

REST_FRAMEWORK: dict[str, Any] = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "apps.api.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    # Public endpoints opt out explicitly with permission_classes = [AllowAny].
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "apps.api.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": env.str("THROTTLE_ANON", default="60/min"),
        "user": env.str("THROTTLE_USER", default="600/min"),
        # Scoped: a view opts in with ``throttle_scope = "auth_login"`` etc.
        "auth_login": env.str("THROTTLE_AUTH_LOGIN", default="5/min"),
        "auth_otp": env.str("THROTTLE_AUTH_OTP", default="5/min"),
        "auth_reset": env.str("THROTTLE_AUTH_RESET", default="5/min"),
    },
    # Number of reverse proxies in front of gunicorn (Caddy = 1). 0 trusts only REMOTE_ADDR, so a client
    # cannot dodge throttles by sending its own X-Forwarded-For.
    "NUM_PROXIES": env.int("NUM_PROXIES", default=0),
    "EXCEPTION_HANDLER": "apps.core.exceptions.handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS: dict[str, Any] = {
    "TITLE": "django-template API",
    "DESCRIPTION": "Versioned REST API. Errors use the `ErrorEnvelope` shape.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "apps.api.schema.add_error_envelope",
    ],
}
