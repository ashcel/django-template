from django_filters import rest_framework as filters

from apps.api.filters import BaseOwnerFilterSet
from apps.notes.models import Note


class NoteFilter(BaseOwnerFilterSet):
    archived = filters.BooleanFilter(field_name="archived_at", lookup_expr="isnull", exclude=True)

    class Meta(BaseOwnerFilterSet.Meta):
        model = Note
        fields = [*BaseOwnerFilterSet.Meta.fields, "archived"]
