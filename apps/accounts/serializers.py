from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User


class EmailField(serializers.EmailField):
    """Trimmed and lower-cased, so lookups and the case-insensitive unique index agree."""

    def to_internal_value(self, data: Any) -> str:
        return super().to_internal_value(data).strip().lower()


def validate_new_password(password: str, *, email: str = "", display_name: str = "") -> str:
    """Run AUTH_PASSWORD_VALIDATORS against an unsaved user, so the answer is the same for any address."""
    try:
        validate_password(password, user=User(email=email, display_name=display_name))
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages)) from exc
    return password


class MessageSerializer(serializers.Serializer):
    detail = serializers.CharField(read_only=True)


class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)


class RegisterSerializer(serializers.Serializer):
    email = EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    display_name = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        validate_new_password(attrs["password"], email=attrs["email"], display_name=attrs["display_name"])
        return attrs


class EmailSerializer(serializers.Serializer):
    email = EmailField(max_length=254)


class CodeSerializer(EmailSerializer):
    code = serializers.CharField(max_length=6, min_length=6)


class LoginSerializer(EmailSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


class PasswordResetConfirmSerializer(CodeSerializer):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        validate_new_password(attrs["new_password"], email=attrs["email"])
        return attrs


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True)

    def validate_refresh(self, value: str) -> str:
        try:
            RefreshToken(value).blacklist()  # type: ignore[arg-type]
        except TokenError as exc:
            raise serializers.ValidationError("Token is invalid or expired.") from exc
        return value


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["public_id", "email", "display_name", "email_verified_at", "date_joined", "last_seen_at"]
        read_only_fields = ["public_id", "email", "email_verified_at", "date_joined", "last_seen_at"]
