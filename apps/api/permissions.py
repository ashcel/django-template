"""Reusable permission classes.

Assign them per view with ``permission_classes = [...]``; ``BaseAPI`` falls back
to ``REQUIRES_AUTH`` when a view sets none.
"""

from rest_framework import permissions

SAFE_METHODS = permissions.SAFE_METHODS


class IsOwner(permissions.BasePermission):
    """Only the row's ``actor`` may touch it — reads included."""

    owner_field = "actor"
    message = "This item does not exist or belongs to a different user."

    def has_object_permission(self, request, view, obj):
        owner_field = getattr(view, "owner_field", None) or self.owner_field
        return getattr(obj, owner_field, None) == request.user


class IsOwnerOrReadOnly(IsOwner):
    """Anyone may read, only the owner may write."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        return super().has_object_permission(request, view, obj)


class IsAdminOrReadOnly(permissions.BasePermission):
    """Public catalogue, staff-only edits."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True

        return bool(request.user and request.user.is_staff)


class IsVerifiedAccount(permissions.BasePermission):
    """Requires an account that finished the OTP signup flow."""

    message = "This account has not been verified yet."

    def has_permission(self, request, view):
        account = getattr(request.user, "account", None)
        return bool(account and account.setup_complete)
