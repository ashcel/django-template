from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenRefreshView as SimpleJWTRefreshView

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.serializers import (
    CodeSerializer,
    EmailSerializer,
    LoginSerializer,
    LogoutSerializer,
    MessageSerializer,
    PasswordResetConfirmSerializer,
    RegisterSerializer,
    TokenPairSerializer,
    UserSerializer,
)
from apps.api.authentication import token_pair_for_user

# Same text whether or not the address exists.
ACCEPTED = {"detail": "If the address can be used, a code has been sent to it."}


class PublicView(generics.GenericAPIView):
    """Auth endpoints take no credentials, so skip authentication (an expired header must not 401 them)."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    pagination_class = None


class RegisterView(PublicView):
    serializer_class = RegisterSerializer
    throttle_scope = "auth_otp"

    @extend_schema(responses={202: MessageSerializer})
    def post(self, request: Request) -> Response:
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.register(**data.validated_data)
        return Response(ACCEPTED, status=status.HTTP_202_ACCEPTED)


class VerifyEmailView(PublicView):
    serializer_class = CodeSerializer
    throttle_scope = "auth_otp"

    @extend_schema(responses={200: MessageSerializer})
    def post(self, request: Request) -> Response:
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.verify_email(**data.validated_data)
        return Response({"detail": "Email verified."})


class ResendOtpView(PublicView):
    serializer_class = EmailSerializer
    throttle_scope = "auth_otp"

    @extend_schema(responses={202: MessageSerializer})
    def post(self, request: Request) -> Response:
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.resend_verification(**data.validated_data)
        return Response(ACCEPTED, status=status.HTTP_202_ACCEPTED)


class LoginView(PublicView):
    serializer_class = LoginSerializer
    throttle_scope = "auth_login"

    @extend_schema(responses={200: TokenPairSerializer})
    def post(self, request: Request) -> Response:
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = services.authenticate_credentials(**data.validated_data)
        return Response(token_pair_for_user(user))


class RefreshView(SimpleJWTRefreshView):
    """Rotates the refresh token; a blacklisted or expired one is a 401 ``token_not_valid``."""

    throttle_scope = "auth_login"


class LogoutView(PublicView):
    serializer_class = LogoutSerializer

    @extend_schema(responses={204: None})
    def post(self, request: Request) -> Response:
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetView(PublicView):
    serializer_class = EmailSerializer
    throttle_scope = "auth_reset"

    @extend_schema(responses={202: MessageSerializer})
    def post(self, request: Request) -> Response:
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.request_password_reset(**data.validated_data)
        return Response(ACCEPTED, status=status.HTTP_202_ACCEPTED)


class PasswordResetConfirmView(PublicView):
    serializer_class = PasswordResetConfirmSerializer
    throttle_scope = "auth_reset"

    @extend_schema(responses={200: MessageSerializer})
    def post(self, request: Request) -> Response:
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.confirm_password_reset(**data.validated_data)
        return Response({"detail": "Password updated."})


class MeView(generics.RetrieveUpdateAPIView):
    """The signed-in user's profile. Only ``display_name`` is writable."""

    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self) -> User:
        return cast(User, self.request.user)
