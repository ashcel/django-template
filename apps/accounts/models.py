from django.contrib.auth.models import User
from django.db import models
from django.utils.timezone import now

from config.models import BaseModel, CustomImageField


class Account(BaseModel):
    """Profile attached one-to-one to ``django.contrib.auth.User``.

    The template keeps the stock User model so ``createsuperuser``, admin and
    simplejwt all work untouched; everything project specific goes here.
    """

    actor = models.OneToOneField(User, on_delete=models.CASCADE, related_name="account")
    setup_complete = models.BooleanField(default=False)
    first_name = models.CharField(max_length=100, null=True, blank=True)
    last_name = models.CharField(max_length=100, null=True, blank=True)
    display_name = models.CharField(max_length=32, null=True, blank=True, unique=True)
    avatar = CustomImageField(upload_to="avatars", null=True, blank=True, max_length=2000)
    is_verified = models.BooleanField(default=False)
    bio = models.TextField(max_length=1000, null=True, blank=True)
    last_activity = models.DateTimeField(auto_now=True)
    account_role = models.ForeignKey("accounts.AccountRole", null=True, blank=True, on_delete=models.SET_NULL)

    def __str__(self):
        return f"{self.actor}"

    def get_avatar(self):
        if not self.avatar:
            return None

        return self.avatar.url


class AccountRole(BaseModel):
    label = models.CharField(max_length=32, unique=True)
    public = models.BooleanField(default=True)

    def __str__(self):
        return self.label


class AccountSocialPlatform(BaseModel):
    url = models.URLField(null=True, blank=True)
    name = models.CharField(max_length=150, null=True, blank=True)
    thumbnail = models.ImageField(upload_to="thumbnails", null=True, blank=True)

    def __str__(self):
        return self.name or self.uid


class AccountSocialLink(BaseModel):
    actor = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="social_links")
    handle = models.CharField(max_length=1100, null=True, blank=True)
    platform = models.ForeignKey("accounts.AccountSocialPlatform", null=True, on_delete=models.SET_NULL)

    def __str__(self):
        return f"{self.platform} / {self.handle}"


class OTPToken(BaseModel):
    """One-shot code with an expiry. Subclass it per flow, never reuse one."""

    otp = models.CharField(max_length=6)
    used_on = models.DateTimeField(null=True, blank=True)
    expires_on = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True

    def is_valid(self):
        if self.expires_on and now() > self.expires_on:
            return False

        return self.used_on is None


class AccountCreationOTP(OTPToken):
    pass


class ResetPasswordOTP(OTPToken):
    pass
