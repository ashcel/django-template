"""Authentication and profile endpoints.

POST   /api/v1/auth/login/                    obtain an access/refresh pair
POST   /api/v1/auth/refresh/                  rotate the pair
POST   /api/v1/auth/register/                 create an account, mail an OTP
POST   /api/v1/auth/confirm-signup/           finish signup with the OTP
POST   /api/v1/auth/resend-otp/               mail a fresh signup OTP
POST   /api/v1/auth/request-reset-password/   mail a password-reset OTP
POST   /api/v1/auth/confirm-reset-password/   set a new password with the OTP
GET    /api/v1/account/me/                    the caller's profile
PATCH  /api/v1/account/me/                    update the caller's profile
...    /api/v1/social-links/                  CRUD over the caller's links
GET    /api/v1/social-platforms/              the platforms to link against
"""

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db.transaction import atomic
from rest_framework import decorators
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.response import Response
from rest_framework_simplejwt.serializers import TokenRefreshSerializer

from apps.accounts.methods import mark_as_used
from apps.accounts.models import (
    AccountCreationOTP,
    AccountSocialLink,
    AccountSocialPlatform,
    ResetPasswordOTP,
)
from apps.api.base_api import BaseAPI
from apps.api.base_rest import BaseREST, ReadOnlyREST
from apps.api.methods import create_account, issue_otp, send_otp_email
from apps.api.v1.serializers.account import (
    AccountSocialLinkSerializer,
    AccountSocialPlatformSerializer,
    ConfirmAccountSerializer,
    ConfirmResetPasswordSerializer,
    LoginSerializer,
    PrivilegedAccountSerializer,
    RegisterSerializer,
    ResendOTPSerializer,
    ResetPasswordRequestSerializer,
    UpdateAccountSerializer,
)
from config.exceptions import APIAccessDenied, APIException


class AuthAPI(BaseAPI):
    """Anonymous endpoints: sign in, sign up, recover a password."""

    REQUIRES_AUTH = False

    @decorators.action(methods=["POST"], detail=False, url_path="login", url_name="login")
    def login(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})

        try:
            serializer.is_valid(raise_exception=True)
        except AuthenticationFailed:
            raise APIAccessDenied(
                code="invalid_credentials",
                message="The credentials you have provided are invalid",
            )

        return Response(serializer.validated_data)

    @decorators.action(methods=["POST"], detail=False, url_path="refresh", url_name="refresh")
    def refresh(self, request):
        serializer = TokenRefreshSerializer(data=request.data)

        try:
            serializer.is_valid(raise_exception=True)
        except AuthenticationFailed:
            raise APIAccessDenied(code="invalid_token", message="This refresh token is invalid or expired")

        return Response(serializer.validated_data)

    @atomic
    @decorators.action(methods=["POST"], detail=False, url_path="register", url_name="register")
    def register(self, request):
        data = RegisterSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        actor = create_account(
            username=data.validated_data["username"],
            password=data.validated_data["password"],
            first_name=data.validated_data.get("first_name"),
            last_name=data.validated_data.get("last_name"),
        )

        otp = issue_otp(AccountCreationOTP, actor=actor)
        send_otp_email(recipient=actor.username, otp=otp, subject="Confirm your account")

        return Response({"success": True}, status=201)

    @decorators.action(methods=["POST"], detail=False, url_path="resend-otp", url_name="resend-otp")
    def resend_otp(self, request):
        data = ResendOTPSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        actor = self._get_user(data.validated_data["username"])

        otp = issue_otp(AccountCreationOTP, actor=actor)
        send_otp_email(recipient=actor.username, otp=otp, subject="Confirm your account")

        return Response({"success": True})

    @atomic
    @decorators.action(methods=["POST"], detail=False, url_path="confirm-signup", url_name="confirm-signup")
    def confirm_signup(self, request):
        data = ConfirmAccountSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        actor = authenticate(
            username=data.validated_data["username"],
            password=data.validated_data["password"],
        )

        if not actor:
            raise APIAccessDenied(
                code="invalid_credentials",
                message="The credentials you have provided are invalid",
            )

        if actor.account.setup_complete:
            raise APIException(code="already_setup", message="This user account is already setup")

        otp = self._get_valid_otp(AccountCreationOTP, actor, data.validated_data["otp"])

        mark_as_used(otp=otp)
        actor.account.setup_complete = True
        actor.account.save(update_fields=["setup_complete"])

        return Response({"success": True})

    @decorators.action(
        methods=["POST"],
        detail=False,
        url_path="request-reset-password",
        url_name="request-reset-password",
    )
    def request_reset_password(self, request):
        data = ResetPasswordRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        actor = self._get_user(data.validated_data["username"])

        otp = issue_otp(ResetPasswordOTP, actor=actor)
        send_otp_email(recipient=actor.username, otp=otp, subject="Reset your password")

        return Response({"success": True})

    @atomic
    @decorators.action(
        methods=["POST"],
        detail=False,
        url_path="confirm-reset-password",
        url_name="confirm-reset-password",
    )
    def confirm_reset_password(self, request):
        data = ConfirmResetPasswordSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        actor = self._get_user(data.validated_data["username"])
        otp = self._get_valid_otp(ResetPasswordOTP, actor, data.validated_data["otp"])

        mark_as_used(otp=otp)
        actor.set_password(raw_password=data.validated_data["password"])
        actor.save(update_fields=["password"])

        return Response({"success": True})

    @staticmethod
    def _get_user(username):
        try:
            return User.objects.get(username=username)
        except User.DoesNotExist:
            # Deliberately vague: don't confirm whether an address is registered.
            raise APIException(code="invalid_request", message="We could not process this request.")

    @staticmethod
    def _get_valid_otp(model, actor, value):
        try:
            otp = model.objects.get(actor=actor, otp=value.lower())
        except model.DoesNotExist:
            raise APIException(code="invalid_otp", message="You've entered an invalid OTP.")

        if not otp.is_valid():
            raise APIException(code="invalid_otp", message="Your OTP is invalid or has expired.")

        return otp


class AccountAPI(BaseAPI):
    """The signed-in user's own profile."""

    REQUIRES_AUTH = True

    @decorators.action(methods=["GET", "PATCH"], detail=False, url_path="me", url_name="me")
    def me(self, request):
        if request.method == "PATCH":
            update = UpdateAccountSerializer(instance=request.user.account, data=request.data, partial=True)
            update.is_valid(raise_exception=True)
            update.save()
            request.user.refresh_from_db()

        return Response(PrivilegedAccountSerializer(instance=request.user).data)


class SocialLinkAPI(BaseREST):
    """CRUD over the caller's own social links — a worked BaseREST example."""

    model = AccountSocialLink
    serializer_class = AccountSocialLinkSerializer
    REQUIRES_AUTH = True
    owner_field = "actor"
    search_fields = ["handle", "platform__name"]

    def get_queryset(self):
        return super().get_queryset().select_related("platform").filter(actor=self.request.user)


class SocialPlatformAPI(ReadOnlyREST):
    """Read-only catalogue of platforms a link can point at."""

    model = AccountSocialPlatform
    serializer_class = AccountSocialPlatformSerializer
    search_fields = ["name"]
    ordering = ["name"]
