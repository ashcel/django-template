from typing import Any

import pytest
from django.contrib.auth.models import Group, Permission
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.viewsets import ModelViewSet

from apps.accounts.tests.factories import UserFactory
from apps.api.permissions import HasModelPerm, IsAdminOrReadOnly, IsEmailVerified
from apps.core.serializers import BaseModelSerializer
from apps.media.models import Media

pytestmark = pytest.mark.django_db
factory = APIRequestFactory()
view: Any = None


class _MediaSerializer(BaseModelSerializer):
    class Meta(BaseModelSerializer.Meta):
        model = Media
        fields = BaseModelSerializer.Meta.fields


class _PermView(ModelViewSet):
    queryset = Media.objects.order_by("pk")
    serializer_class = _MediaSerializer
    permission_classes = [HasModelPerm]


def _call(method, user):
    request = getattr(factory, method)("/x/")
    force_authenticate(request, user=user)
    return _PermView.as_view({"get": "list", "post": "create"})(request)


def test_has_model_perm_checks_reads_too():
    user = UserFactory()
    assert _call("get", user).status_code == 403

    group = Group.objects.create(name="readers")
    group.permissions.add(Permission.objects.get(codename="view_media"))
    user.groups.add(group)
    user = type(user).objects.get(pk=user.pk)  # drop the cached permission set

    assert _call("get", user).status_code == 200
    assert _call("post", user).status_code == 403


def test_is_admin_or_read_only():
    permission = IsAdminOrReadOnly()
    staff, member = UserFactory(is_staff=True), UserFactory()

    def allowed(method, user):
        request = Request(getattr(factory, method)("/x/"))
        request.user = user
        return permission.has_permission(request, view)

    assert allowed("get", member)
    assert not allowed("post", member)
    assert allowed("post", staff)


def test_is_email_verified():
    permission = IsEmailVerified()

    def allowed(user):
        request = Request(factory.get("/x/"))
        request.user = user
        return permission.has_permission(request, view)

    assert allowed(UserFactory())
    assert not allowed(UserFactory(email_verified_at=None))
    from django.contrib.auth.models import AnonymousUser

    assert not allowed(AnonymousUser())
