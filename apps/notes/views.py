from typing import Any, cast

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import User
from apps.api.base_rest import BaseREST
from apps.api.permissions import IsOwner
from apps.notes import selectors, services
from apps.notes.filters import NoteFilter
from apps.notes.models import Note
from apps.notes.serializers import NoteSerializer


class NoteAPI(BaseREST):
    model = Note
    serializer_class = NoteSerializer
    filterset_class = NoteFilter
    owner_field = "owner"
    search_fields = ["title", "body"]
    permission_classes = [*BaseREST.permission_classes, IsOwner]

    def get_queryset(self) -> QuerySet[Any]:
        if getattr(self, "swagger_fake_view", False):  # schema generation has no real user
            return Note.objects.none()
        return selectors.notes_for(cast(User, self.request.user))

    @extend_schema(request=None, responses=NoteSerializer)
    @action(detail=True, methods=["post"])
    def archive(self, request: Request, public_id: str | None = None) -> Response:
        note = services.archive_note(self.get_object())
        return Response(self.get_serializer(note).data)
