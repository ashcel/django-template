"""Serializer building blocks shared across v1."""

from rest_framework import serializers


class ForeignField(serializers.RelatedField):
    """Represents a relation by the target's public ``uid``.

    Usage::

        author = ForeignField(queryset=Account.objects.all())

    Reads return ``"6f1c..."``; writes accept the same string and hand the
    resolved instance to the serializer.
    """

    def to_representation(self, obj):
        return obj.uid

    def to_internal_value(self, value):
        model = self.queryset.model
        try:
            return model.objects.get(uid=value)
        except model.DoesNotExist:
            raise serializers.ValidationError(f"{value} is not a valid choice.")


class BaseModelSerializer(serializers.ModelSerializer):
    """ModelSerializer for anything inheriting ``config.models.BaseModel``.

    Exposes ``uid``/``created_on``/``updated_on`` read-only, so subclasses only
    have to list their own fields::

        class ArticleSerializer(BaseModelSerializer):
            class Meta(BaseModelSerializer.Meta):
                model = Article
                fields = BaseModelSerializer.Meta.fields + ["title", "body"]
    """

    class Meta:
        fields = ["uid", "created_on", "updated_on"]
        read_only_fields = ["uid", "created_on", "updated_on"]
