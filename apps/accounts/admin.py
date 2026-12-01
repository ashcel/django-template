from django.contrib import admin

from apps.accounts.models import (
    Account,
    AccountCreationOTP,
    AccountRole,
    AccountSocialLink,
    AccountSocialPlatform,
    ResetPasswordOTP,
)


class AccountAdmin(admin.ModelAdmin):
    autocomplete_fields = ["actor"]
    search_fields = ["uid", "display_name", "actor__username"]
    list_display = ["actor", "display_name", "account_role", "created_on"]


class RoleAdmin(admin.ModelAdmin):
    search_fields = ["label", "uid"]
    list_display = ["id", "label", "public"]


class AccountSocialLinkAdmin(admin.ModelAdmin):
    search_fields = ["handle", "platform__name", "actor__email", "uid"]
    list_display = ["handle", "platform", "actor"]
    autocomplete_fields = ["actor", "platform"]


class AccountSocialPlatformAdmin(admin.ModelAdmin):
    search_fields = ["name", "uid"]
    list_display = ["name", "thumbnail", "url"]


class OTPAdmin(admin.ModelAdmin):
    search_fields = ["otp", "uid", "actor__username"]
    list_display = ["actor", "otp", "expires_on", "used_on"]


admin.site.register(Account, AccountAdmin)
admin.site.register(AccountRole, RoleAdmin)
admin.site.register(AccountSocialLink, AccountSocialLinkAdmin)
admin.site.register(AccountSocialPlatform, AccountSocialPlatformAdmin)
admin.site.register(AccountCreationOTP, OTPAdmin)
admin.site.register(ResetPasswordOTP, OTPAdmin)
