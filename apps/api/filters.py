from typing import Any

from django.db.models import QuerySet
from django_filters import rest_framework as filters


class SelfOwnedFilter(filters.BooleanFilter):
    """``?self=true`` narrows a list to rows owned by the caller.

    ``user_field`` is the FK to the user model, ``owner`` for anything inheriting ``OwnedModel``.
    """

    def __init__(self, *args: Any, user_field: str = "owner", **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.user_field = user_field

    def filter(self, qs: QuerySet[Any], value: Any) -> QuerySet[Any]:
        if value:
            return qs.filter(**{self.user_field: self.parent.request.user})
        return qs


class BaseOwnerFilterSet(filters.FilterSet):
    """Ownership filters every ``OwnedModel`` gets for free.

    Subclass it and add your own fields::

        class ArticleFilter(BaseOwnerFilterSet):
            title = filters.CharFilter(lookup_expr="icontains")

            class Meta(BaseOwnerFilterSet.Meta):
                model = Article
                fields = [*BaseOwnerFilterSet.Meta.fields, "title"]
    """

    self = SelfOwnedFilter(label="Only mine")
    owner = filters.UUIDFilter(field_name="owner__public_id", label="Owner public id")

    class Meta:
        fields = ["self", "owner"]
