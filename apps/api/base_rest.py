"""CRUD viewsets.

``BaseREST`` is the one to use. It is plain DRF — list/create/retrieve/update/
partial_update/destroy come from the standard mixins, so filtering, pagination,
permissions and the browsable API all behave the way the DRF docs say they do.
The project-specific parts are: rows are addressed by their public ``uid``,
errors come out in the ``{"error", "code"}`` shape, and ``owner_field`` stamps
the caller onto new rows.

``ReadOnlyREST`` is the same thing without the write actions.

``FormBasedREST`` is the alternative for projects that also render server-side
pages and want one set of validation rules for both.
"""

from rest_framework import mixins
from rest_framework.response import Response

from apps.api.base_api import BaseAPI
from config.exceptions import APIException, APINotFound


class RESTBase(BaseAPI):
    """Shared configuration for the REST viewsets below.

    Not useful on its own — it carries no actions. Inherit ``BaseREST`` or
    ``ReadOnlyREST``, or compose your own action set — ``RESTBase`` first, so
    its ``perform_create`` wins over ``CreateModelMixin``'s no-op one::

        class ArticleAPI(RESTBase, mixins.ListModelMixin, mixins.CreateModelMixin):
            ...
    """

    #: Model the viewset operates on. Used by the default get_queryset().
    model = None

    #: Single serializer for both input and output.
    serializer_class = None

    #: Optional lighter serializer for the list action.
    list_serializer_class = None

    #: django-filter FilterSet driving the query parameters.
    filterset_class = None

    #: Fields ``?search=`` looks in.
    search_fields = []

    #: Fields ``?ordering=`` may sort by; prefix with "-" in the request for
    #: descending. ``ordering`` below is the default when none is given.
    ordering_fields = ["created_on", "updated_on"]
    ordering = ["-created_on"]

    #: Name of the FK to auth.User that is auto-filled on create, e.g. "actor".
    #: Leave None when rows have no owner.
    owner_field = None

    #: Rows are addressed by their public uid, never by the database pk.
    lookup_field = "uid"

    def get_queryset(self):
        if self.model is None:
            raise NotImplementedError(f"{type(self).__name__} must set `model` or override get_queryset()")

        return self.model._default_manager.all()

    def get_serializer_class(self):
        if self.action == "list" and self.list_serializer_class:
            return self.list_serializer_class

        if self.serializer_class is None:
            raise NotImplementedError(
                f"{type(self).__name__} must set `serializer_class` or override get_serializer_class()"
            )

        return self.serializer_class

    def get_object(self):
        """Fetch by uid, respecting get_queryset() and object permissions."""
        queryset = self.get_queryset()
        lookup = self.kwargs[self.lookup_url_kwarg or self.lookup_field]

        try:
            instance = queryset.get(**{self.lookup_field: lookup})
        except queryset.model.DoesNotExist:
            raise APINotFound()

        self.check_object_permissions(self.request, instance)
        return instance

    def perform_create(self, serializer):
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

    Minimal usage::

        class ArticleAPI(BaseREST):
            model = Article
            serializer_class = ArticleSerializer
            REQUIRES_AUTH = True
            owner_field = "actor"
            search_fields = ["title"]

    Endpoints produced by the router::

        GET    /articles/          list      (paginated, filtered, searchable)
        POST   /articles/          create    (owner_field stamped on)
        GET    /articles/{uid}/    retrieve
        PUT    /articles/{uid}/    update
        PATCH  /articles/{uid}/    partial_update
        DELETE /articles/{uid}/    destroy

    Override ``get_queryset()`` for anything non-trivial — restricting rows to
    the caller, ``select_related`` for the serializer, soft-delete filters::

        def get_queryset(self):
            return super().get_queryset().filter(actor=self.request.user)
    """


class ReadOnlyREST(RESTBase, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    """``list`` and ``retrieve`` only — for catalogues and reference data.

    The write actions are genuinely absent rather than merely undocumented, so
    the router does not route POST/PUT/PATCH/DELETE at the viewset::

        class CountryAPI(ReadOnlyREST):
            model = Country
            serializer_class = CountrySerializer
    """


class FormBasedREST(BaseREST):
    """Alternative BaseREST that uses Django Forms for validation.

    Use when you have a CMS that shares form logic with the API: the form owns
    the rules, the serializer only shapes the response. Reads (list, retrieve)
    and destroy still come from ``BaseREST``.
    """

    #: A ``config.forms.BaseModelForm`` subclass.
    form_class = None

    def get_form_class(self):
        if self.form_class is None:
            raise NotImplementedError(f"{type(self).__name__} must set `form_class`")

        return self.form_class

    def create(self, request, *args, **kwargs):
        form = self.get_form_class()(data=request.data, files=request.FILES, actor=request.user)

        if not form.is_valid():
            raise APIException(code="form_invalid", message=form.errors)

        instance = form.save()
        return Response(self.get_serializer(instance=instance).data, status=201)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        form = self.get_form_class()(
            data=request.data,
            files=request.FILES,
            instance=instance,
            actor=request.user,
            update=partial,
        )

        if not form.is_valid():
            raise APIException(code="form_invalid", message=form.errors)

        instance = form.save()
        return Response(self.get_serializer(instance=instance).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)
