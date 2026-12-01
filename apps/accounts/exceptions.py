from rest_framework import status

from apps.core.exceptions import DomainError


class InvalidCredentials(DomainError):
    """Wrong password, unknown email, inactive or (unless allowed) unverified account: one answer for all."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "invalid_credentials"
    default_message = "Invalid email or password."


class InvalidCode(DomainError):
    """Wrong, expired, used, locked or never-issued code: one answer for all."""

    default_code = "invalid_code"
    default_message = "The code is invalid or has expired."
