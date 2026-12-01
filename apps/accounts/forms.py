"""Django forms for the accounts app.

Only needed when the project also renders server-side pages (a CMS or a
classic login screen). The API in ``apps/api`` uses serializers, not these —
see ``FormBasedREST`` if you want to share one set of rules between both.
"""

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.core.validators import RegexValidator

from apps.accounts.models import AccountCreationOTP, AccountSocialLink, AccountSocialPlatform
from config.forms import BaseModelForm


class RegisterForm(forms.ModelForm):
    email_regex = RegexValidator(
        regex=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
        message="Please enter a valid email address",
    )
    first_name = forms.CharField(label="First Name")
    last_name = forms.CharField(label="Last Name")
    username = forms.EmailField(label="Email", validators=[email_regex])
    password = forms.CharField(widget=forms.PasswordInput)
    password_confirm = forms.CharField(label="Repeat Password", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "username",
            "password",
            "password_confirm",
        ]

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Email is already taken.")
        return username

    def clean_password(self):
        password = self.cleaned_data.get("password")
        password_confirm = self.data.get("password_confirm")

        if password != password_confirm:
            raise forms.ValidationError("Passwords don't match")

        return password


class LoginForm(AuthenticationForm):
    remember_me = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={"class": "mr-2"}))


class OTPRegistrationForm(forms.ModelForm):
    otp = forms.CharField(max_length=6, widget=forms.TextInput(attrs={"placeholder": "_ _ _ _ _ _"}))
    username = forms.CharField(widget=forms.HiddenInput())

    class Meta:
        model = AccountCreationOTP
        fields = [
            "username",
            "otp",
        ]

    def clean_otp(self):
        try:
            otp = AccountCreationOTP.objects.get(
                actor__username=self.cleaned_data["username"],
                otp=self.cleaned_data["otp"].lower(),
            )

            if not otp.is_valid():
                raise forms.ValidationError("Your OTP has been expired.")

        except AccountCreationOTP.DoesNotExist:
            raise forms.ValidationError("Invalid OTP")

        return self.cleaned_data["otp"]


class AccountSocialLinkForm(BaseModelForm):
    platform = forms.ModelChoiceField(queryset=AccountSocialPlatform.objects.all(), to_field_name="uid")

    class Meta:
        model = AccountSocialLink
        fields = [
            "handle",
            "platform",
            "actor",
        ]
