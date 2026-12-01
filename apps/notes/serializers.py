from apps.core.serializers import BaseModelSerializer, PublicIdRelatedField
from apps.notes.models import Note


class NoteSerializer(BaseModelSerializer):
    owner = PublicIdRelatedField(read_only=True)

    class Meta(BaseModelSerializer.Meta):
        model = Note
        fields = [*BaseModelSerializer.Meta.fields, "title", "body", "archived_at", "owner"]
        read_only_fields = [*BaseModelSerializer.Meta.read_only_fields, "archived_at"]
