from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.files.uploadedfile import InMemoryUploadedFile
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.accounts.models import Account, AccountSocialLink, AccountSocialPlatform
from apps.api.v1.serializers.base import BaseModelSerializer, ForeignField
from apps.media.consts import MAX_AVATAR_SIZE
from apps.media.methods import resize_image_upload
from config.exceptions import APIAccessDenied


class AccountSocialPlatformSerializer(BaseModelSerializer):
    thumbnail = serializers.SerializerMethodField()

    class Meta(BaseModelSerializer.Meta):
        model = AccountSocialPlatform
        fields = ["uid", "name", "thumbnail", "url"]

    def get_thumbnail(self, instance: AccountSocialPlatform) -> str:
        return instance.thumbnail.url if instance.thumbnail else ""


class AccountSocialLinkSerializer(BaseModelSerializer):
    platform = ForeignField(queryset=AccountSocialPlatform.objects.all())
    platform_name = serializers.CharField(source="platform.name", read_only=True)
    prefix_url = serializers.CharField(source="platform.url", read_only=True)
    thumbnail = serializers.SerializerMethodField()

    class Meta(BaseModelSerializer.Meta):
        model = AccountSocialLink
        fields = ["uid", "handle", "platform", "platform_name", "prefix_url", "thumbnail"]

    def get_thumbnail(self, instance: AccountSocialLink) -> str:
        if instance.platform and instance.platform.thumbnail:
            return instance.platform.thumbnail.url
        return ""


class AccountSerializer(serializers.ModelSerializer):
    """Public view of a user — the profile, not the auth row."""

    id = serializers.CharField(source="account.uid", read_only=True)
    display_name = serializers.CharField(source="account.display_name", read_only=True)
    first_name = serializers.CharField(source="account.first_name", read_only=True)
    last_name = serializers.CharField(source="account.last_name", read_only=True)
    bio = serializers.CharField(source="account.bio", read_only=True)
    is_verified = serializers.BooleanField(source="account.is_verified", read_only=True)
    account_role = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()
    social_links = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "display_name",
            "first_name",
            "last_name",
            "bio",
            "avatar",
            "is_verified",
            "account_role",
            "social_links",
        ]

    def get_account_role(self, instance: User) -> str:
        account = getattr(instance, "account", None)
        if account and account.account_role:
            return account.account_role.label
        return None

    def get_avatar(self, instance: User) -> str:
        account = getattr(instance, "account", None)
        return account.get_avatar() if account else None

    def get_social_links(self, instance: User):
        return AccountSocialLinkSerializer(instance.social_links.all(), many=True).data


class PrivilegedAccountSerializer(AccountSerializer):
    """Same as AccountSerializer plus the fields only the owner may see."""

    class Meta(AccountSerializer.Meta):
        model = User
        fields = AccountSerializer.Meta.fields + ["username", "email"]


class UpdateAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["first_name", "last_name", "display_name", "bio", "avatar"]

    def validate_avatar(self, value: InMemoryUploadedFile):
        return resize_image_upload(value, MAX_AVATAR_SIZE)


class LoginSerializer(TokenObtainPairSerializer):
    """simplejwt's token pair, refused for accounts that skipped OTP setup."""

    def validate(self, attrs):
        data = super().validate(attrs)

        account = getattr(self.user, "account", None)
        if account and not account.setup_complete:
            raise APIAccessDenied(
                code="account_incomplete",
                message="This account has not been verified yet",
            )

        data["account"] = AccountSerializer(instance=self.user).data
        return data


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(required=False)
    last_name = serializers.CharField(required=False)
    username = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True, validators=[validate_password])


class ResendOTPSerializer(serializers.Serializer):
    username = serializers.EmailField(required=True)


class ConfirmAccountSerializer(serializers.Serializer):
    username = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)
    otp = serializers.CharField(required=True)


class ResetPasswordRequestSerializer(serializers.Serializer):
    username = serializers.EmailField(required=True)


class ConfirmResetPasswordSerializer(serializers.Serializer):
    username = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True, validators=[validate_password])
    otp = serializers.CharField(required=True)
