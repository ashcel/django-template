"""CRUD viewsets.

``BaseREST`` is plain DRF: list/create/retrieve/update/partial_update/destroy come from the standard
mixins, so filtering, pagination, permissions and the browsable API behave as the DRF docs say.
What the project adds: rows are addressed by ``public_id`` (never the pk), errors use the envelope
from ``apps.core.exceptions``, and ``owner_field`` stamps the caller onto new rows.

Permissions come from ``REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"]`` (``IsAuthenticated``). A public
endpoint opts out explicitly with ``permission_classes = [AllowAny]``.

``ReadOnlyREST`` is the same without the write actions.
"""

from typing import Any

from django.core.exceptions import ValidationError
from django.db.models import Model, QuerySet
from rest_framework import mixins, viewsets
from rest_framework.serializers import BaseSerializer

from apps.core.exceptions import NotFound


class RESTBase(viewsets.GenericViewSet):
    """Shared configuration. Carries no actions; inherit ``BaseREST`` or ``ReadOnlyREST``.

    To compose your own action set, put ``RESTBase`` first so its ``perform_create`` wins over the
    no-op one in ``CreateModelMixin``::

        class ArticleAPI(RESTBase, mixins.ListModelMixin, mixins.CreateModelMixin): ...
    """

    #: Model the viewset operates on. Used by the default ``get_queryset()``.
    model: type[Model] | None = None

    #: Single serializer for input and output.
    serializer_class: type[BaseSerializer] | None = None

    #: Optional lighter serializer for the list action.
    list_serializer_class: type[BaseSerializer] | None = None

    #: django-filter ``FilterSet`` driving the query parameters.
    filterset_class: Any = None

    #: Fields ``?search=`` looks in.
    search_fields: list[str] = []

    #: Fields ``?ordering=`` may sort by (prefix with "-" for descending). ``ordering`` is the default.
    ordering_fields = ["created_at", "updated_at"]
    ordering = ["-created_at"]

    #: Name of the FK to the user model that is filled on create, e.g. "owner". None when rows have no owner.
    owner_field: str | None = None

    #: Rows are addressed by their public id, never by the database pk.
    lookup_field = "public_id"

    def get_queryset(self) -> QuerySet[Any]:
        if self.model is None:
            raise NotImplementedError(f"{type(self).__name__} must set `model` or override get_queryset()")
        return self.model._default_manager.all()

    def get_serializer_class(self) -> type[BaseSerializer]:
        if self.action == "list" and self.list_serializer_class:
            return self.list_serializer_class
        if self.serializer_class is None:
            raise NotImplementedError(
                f"{type(self).__name__} must set `serializer_class` or override get_serializer_class()"
            )
        return self.serializer_class

    def get_object(self) -> Any:
        """Fetch by ``public_id``. A malformed id is a 404, like a missing row."""
        queryset = self.filter_queryset(self.get_queryset())
        lookup = self.kwargs[self.lookup_url_kwarg or self.lookup_field]
        try:
            instance = queryset.get(**{self.lookup_field: lookup})
        except (queryset.model.DoesNotExist, ValidationError, ValueError) as exc:
            raise NotFound() from exc
        self.check_object_permissions(self.request, instance)
        return instance

    def perform_create(self, serializer: BaseSerializer) -> None:
        if self.owner_field:
            serializer.save(**{self.owner_field: self.request.user})
        else:
            serializer.save()


class BaseREST(
    RESTBase,
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
):
    """Full CRUD over one model.

    ::

        class ArticleAPI(BaseREST):
            model = Article
            serializer_class = ArticleSerializer
            owner_field = "owner"
            search_fields = ["title"]

    Endpoints produced by the router::

        GET    /articles/               list      (paginated, filtered, searchable)
        POST   /articles/               create    (owner_field stamped on)
        GET    /articles/{public_id}/   retrieve
        PUT    /articles/{public_id}/   update
        PATCH  /articles/{public_id}/   partial_update
        DELETE /articles/{public_id}/   destroy

    Override ``get_queryset()`` for anything non-trivial. Call a selector that applies the
    ``select_related``/``prefetch_related`` the serializer needs::

        def get_queryset(self):
            return selectors.articles_for(self.request.user)
    """


class ReadOnlyREST(RESTBase, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """``list`` and ``retrieve`` only, for catalogues and reference data.

    The write actions are absent, so the router does not route POST/PUT/PATCH/DELETE at the viewset.
    """
