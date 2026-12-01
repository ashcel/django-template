from typing import Any, cast

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import User
from apps.api.base_rest import RESTBase
from apps.api.permissions import IsOwner
from apps.media import selectors, services
from apps.media.models import Media
from apps.media.serializers import MediaSerializer


class MediaAPI(RESTBase, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin):
    """Upload (multipart ``file``), list, fetch and delete the caller's own files."""

    model = Media
    serializer_class = MediaSerializer
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [*RESTBase.permission_classes, IsOwner]
    owner_field = "owner"
    ordering_fields = ["created_at", "file_size"]

    def get_queryset(self) -> QuerySet[Any]:
        if getattr(self, "swagger_fake_view", False):  # schema generation has no real user
            return Media.objects.none()
        return selectors.media_for(cast(User, self.request.user))

    @extend_schema(request={"multipart/form-data": MediaSerializer}, responses={201: MediaSerializer})
    def create(self, request: Request) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        media = services.upload_media(serializer.validated_data["file"], cast(User, request.user))
        media = selectors.media_for(cast(User, request.user)).get(pk=media.pk)
        return Response(self.get_serializer(media).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance: Media) -> None:
        services.delete_media(instance)
