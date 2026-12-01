from rest_framework import serializers

from apps.core.serializers import BaseModelSerializer, PublicIdRelatedField
from apps.media.models import Media


class MediaSerializer(BaseModelSerializer):
    owner = PublicIdRelatedField(read_only=True)
    url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()

    class Meta(BaseModelSerializer.Meta):
        model = Media
        fields = [
            *BaseModelSerializer.Meta.fields,
            "file",
            "url",
            "thumbnail_url",
            "file_name",
            "file_size",
            "file_type",
            "status",
            "metadata",
            "owner",
        ]
        read_only_fields = [
            *BaseModelSerializer.Meta.read_only_fields,
            "url",
            "thumbnail_url",
            "file_name",
            "file_size",
            "file_type",
            "status",
            "metadata",
        ]
        extra_kwargs = {"file": {"write_only": True, "required": True, "allow_null": False}}

    def get_url(self, obj: Media) -> str | None:
        return obj.url

    def get_thumbnail_url(self, obj: Media) -> str:
        return obj.thumbnail_url
