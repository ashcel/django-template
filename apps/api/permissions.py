"""Reusable permission classes. Assign per view with ``permission_classes = [...]``.

The project default is ``IsAuthenticated``; these add object-level and role rules on top.
"""

from typing import Any

from django.conf import settings
from rest_framework import permissions
from rest_framework.request import Request
from rest_framework.views import APIView

SAFE_METHODS = permissions.SAFE_METHODS


class IsOwner(permissions.BasePermission):
    """Only the row's owner may touch it, reads included."""

    owner_field = "owner"
    message = "This item does not exist or belongs to a different user."

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        owner_field = getattr(view, "owner_field", None) or self.owner_field
        return bool(getattr(obj, owner_field, None) == request.user)


class IsOwnerOrReadOnly(IsOwner):
    """Anyone may read, only the owner may write."""

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        if request.method in SAFE_METHODS:
            return True
        return super().has_object_permission(request, view, obj)


class IsAdminOrReadOnly(permissions.BasePermission):
    """Public catalogue, staff-only edits."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_staff)


class IsEmailVerified(permissions.BasePermission):
    """Requires a user whose email address has been confirmed."""

    message = "Verify your email address first."

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated and request.user.email_verified_at)


class HasModelPerm(permissions.DjangoModelPermissions):
    """Group/permission-based access. Unlike DRF's default, read methods are checked too.

    A view needs a queryset (or ``model``) so Django can derive ``app.view_x`` / ``add_x`` / ``change_x`` /
    ``delete_x``.
    """

    perms_map = {
        **permissions.DjangoModelPermissions.perms_map,
        "GET": ["%(app_label)s.view_%(model_name)s"],
        "HEAD": ["%(app_label)s.view_%(model_name)s"],
    }


class SchemaAccess(permissions.BasePermission):
    """OpenAPI schema and Swagger UI: open while DEBUG is on, staff only otherwise."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if settings.DEBUG:
            return True
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)
