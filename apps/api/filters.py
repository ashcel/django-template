from django_filters import rest_framework as filters


class SelfOwnedFilter(filters.BooleanFilter):
    """``?self=true`` narrows a list to rows owned by the caller.

    ``user_field`` is the FK to ``auth.User`` on the model — ``actor`` for
    anything inheriting ``config.models.BaseModel``.
    """

    def __init__(self, *args, user_field="actor", **kwargs):
        super().__init__(*args, **kwargs)
        self.user_field = user_field

    def filter(self, qs, value):
        if value:
            return qs.filter(**{self.user_field: self.parent.request.user})
        return qs


class BaseOwnerFilterSet(filters.FilterSet):
    """Ownership filters every BaseModel gets for free.

    Subclass it and add your own fields::

        class ArticleFilter(BaseOwnerFilterSet):
            title = filters.CharFilter(lookup_expr="icontains")

            class Meta(BaseOwnerFilterSet.Meta):
                model = Article
                fields = BaseOwnerFilterSet.Meta.fields + ["title"]
    """

    self = SelfOwnedFilter(label="Only mine")
    owner = filters.CharFilter(field_name="actor__account__uid", label="Owner account uid")

    class Meta:
        fields = ["self", "owner"]
