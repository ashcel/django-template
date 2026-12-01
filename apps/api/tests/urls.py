"""Throwaway URLconf: BaseREST / ReadOnlyREST wired over ``apps.media.Media`` (a real BaseModel + OwnedModel).

Used by the api tests through ``@pytest.mark.urls`` and by the schema validation test, so the shipped
schema stays empty until a project adds endpoints.
"""

from typing import Any, cast

from django.db.models import QuerySet
from django.urls import include, path
from django_filters import rest_framework as filters
from rest_framework.permissions import AllowAny
from rest_framework.routers import SimpleRouter

from apps.accounts.models import User
from apps.api.base_rest import BaseREST, ReadOnlyREST
from apps.api.filters import BaseOwnerFilterSet
from apps.api.permissions import IsOwner, IsOwnerOrReadOnly
from apps.core.serializers import BaseModelSerializer, PublicIdRelatedField
from apps.media.models import Media


class MediaSerializer(BaseModelSerializer):
    owner = PublicIdRelatedField(read_only=True)

    class Meta(BaseModelSerializer.Meta):
        model = Media
        fields = [*BaseModelSerializer.Meta.fields, "file_name", "owner"]


class MediaFilter(BaseOwnerFilterSet):
    name = filters.CharFilter(field_name="file_name", lookup_expr="icontains")

    class Meta(BaseOwnerFilterSet.Meta):
        model = Media
        fields = [*BaseOwnerFilterSet.Meta.fields, "name"]


class MineAPI(BaseREST):
    """Owner-scoped CRUD with every convention switched on."""

    model = Media
    serializer_class = MediaSerializer
    filterset_class = MediaFilter
    owner_field = "owner"
    search_fields = ["file_name"]
    permission_classes = [*BaseREST.permission_classes, IsOwner]

    def get_queryset(self) -> QuerySet[Any]:
        if getattr(self, "swagger_fake_view", False):  # schema generation has no real user
            return Media.objects.none()
        return Media.objects.filter(owner=cast(User, self.request.user)).select_related("owner")


class CatalogueAPI(ReadOnlyREST):
    model = Media
    serializer_class = MediaSerializer
    permission_classes = [AllowAny]
    ordering_fields = ["created_at", "file_name"]

    def get_queryset(self) -> QuerySet[Any]:
        return Media.objects.select_related("owner")


class SharedAPI(BaseREST):
    """Anyone authenticated reads, only the owner writes."""

    model = Media
    serializer_class = MediaSerializer
    owner_field = "owner"
    permission_classes = [*BaseREST.permission_classes, IsOwnerOrReadOnly]

    def get_queryset(self) -> QuerySet[Any]:
        return Media.objects.select_related("owner")


class BareAPI(ReadOnlyREST):
    """Misconfigured on purpose (no model, no serializer), so it stays out of the schema."""

    schema = None


router = SimpleRouter()
router.register("mine", MineAPI, basename="mine")
router.register("catalogue", CatalogueAPI, basename="catalogue")
router.register("shared", SharedAPI, basename="shared")
router.register("bare", BareAPI, basename="bare")

urlpatterns = [path("", include(router.urls))]
