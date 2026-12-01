# Adding a New App — Step by Step

This guide walks through adding a new Django app ("articles") to the template,
using `apps.core` (base models, serializers, exceptions) and `apps.api` (viewsets, permissions).

## 1. Scaffold

```bash
cd /path/to/your/project
python manage.py startapp articles apps/articles
```

Configure the app with an explicit dotted name + label so imports stay clean:

```python
# apps/articles/apps.py
from django.apps import AppConfig


class ArticlesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.articles"
    label = "articles"
```

## 2. Register in settings

```python
# config/settings/base.py — LOCAL_APPS
LOCAL_APPS = [
    "apps.core",
    "apps.accounts",
    "apps.api",
    "apps.media",
    "apps.articles",  # <-- add
]
```

## 3. Model: subclass BaseModel

```python
# apps/articles/models.py
from django.db import models

from apps.core.models import BaseModel, OwnedModel


class Article(BaseModel, OwnedModel):
    title = models.CharField(max_length=150)
    body = models.TextField()
    published_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return self.title
```

`BaseModel` is `TimeStampedModel` + `PublicIdModel`: `created_at`/`updated_at` (auto) and a unique
`public_id` UUID. The integer pk stays the primary key for joins, and the API exposes only `public_id`.
There is no default `ordering`; order explicitly per query or view (`BaseREST.ordering` does it for lists).
Add `OwnedModel` only where ownership is real: it adds a nullable `owner` FK to the user model, which
`BaseREST.owner_field`, `IsOwner` and `SelfOwnedFilter` default to.

## 4. Migration

```bash
uv run python manage.py makemigrations articles
```

Applying the migration is a deliberate manual step; see `AGENTS.md`.

## 5. Admin

```python
# apps/articles/admin.py
from django.contrib import admin

from apps.articles.models import Article


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["public_id", "title", "created_at"]
    readonly_fields = ["public_id", "created_at", "updated_at"]
    autocomplete_fields = ["owner"]
```

## 6. Serializer: subclass BaseModelSerializer

```python
# apps/articles/api/serializers.py
from apps.articles.models import Article
from apps.core.serializers import BaseModelSerializer, PublicIdRelatedField


class ArticleSerializer(BaseModelSerializer):
    owner = PublicIdRelatedField(read_only=True)

    class Meta(BaseModelSerializer.Meta):
        model = Article
        fields = [*BaseModelSerializer.Meta.fields, "title", "body", "published_at", "owner"]


class ArticleListSerializer(BaseModelSerializer):
    """Lighter version for list views."""

    class Meta(BaseModelSerializer.Meta):
        model = Article
        fields = ["public_id", "title", "created_at"]
```

- `BaseModelSerializer` exposes `public_id`, `created_at`, `updated_at` read-only.
- `PublicIdRelatedField` shows (and accepts) a relation's `public_id`, never its pk. A malformed value is a
  validation error, not a 500.
- Serializers validate shape only. Business rules belong in a `services.py` function that raises
  `apps.core.exceptions.Conflict`, `BusinessRuleError` and friends.

## 7. Viewset: subclass BaseREST

```python
# apps/articles/api/views.py
from apps.api.base_rest import BaseREST
from apps.api.permissions import IsOwner
from apps.articles.api.serializers import ArticleListSerializer, ArticleSerializer
from apps.articles.models import Article


class ArticleAPI(BaseREST):
    model = Article
    serializer_class = ArticleSerializer
    list_serializer_class = ArticleListSerializer  # optional, lighter for list()
    owner_field = "owner"  # stamps request.user on create
    search_fields = ["title", "body"]
    ordering_fields = ["created_at", "updated_at", "title"]
    ordering = ["-created_at"]
    permission_classes = [*BaseREST.permission_classes, IsOwner]  # IsAuthenticated stays in force

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # drf-spectacular has no real user
            return Article.objects.none()
        # Always select_related/prefetch_related what the serializer reads: tests run in FETCH_RAISE.
        return Article.objects.filter(owner=self.request.user).select_related("owner")
```

Endpoints produced by the router:

| Method | Path | Action |
|--------|------|--------|
| GET | `/api/v1/articles/` | list (paginated, searchable, orderable) |
| POST | `/api/v1/articles/` | create (`owner` filled from the caller) |
| GET | `/api/v1/articles/{public_id}/` | retrieve |
| PUT | `/api/v1/articles/{public_id}/` | update (full) |
| PATCH | `/api/v1/articles/{public_id}/` | partial update |
| DELETE | `/api/v1/articles/{public_id}/` | destroy |

**Read-only?** Use `ReadOnlyREST`: list and retrieve only, the write routes do not exist.

**Public endpoint?** Set `permission_classes = [AllowAny]`. The default is `IsAuthenticated`.

## 8. Wire the router

```python
# apps/api/v1/urls.py
from apps.articles.api.views import ArticleAPI

router.register("articles", ArticleAPI, basename="article")
```

```json
GET /api/v1/articles/?search=django&ordering=title
-> {"count": 2, "next": null, "previous": null, "results": [...]}
```

## 9. Add filters (optional)

```python
# apps/articles/api/filters.py
from django_filters import rest_framework as filters

from apps.api.filters import BaseOwnerFilterSet
from apps.articles.models import Article


class ArticleFilter(BaseOwnerFilterSet):  # adds ?self=true and ?owner=<public_id>
    published = filters.BooleanFilter(field_name="published_at", lookup_expr="isnull", exclude=True)

    class Meta(BaseOwnerFilterSet.Meta):
        model = Article
        fields = [*BaseOwnerFilterSet.Meta.fields, "published"]
```

Then set `filterset_class = ArticleFilter` on the viewset.

## 10. Tests

`apps/api/tests/` is the pattern to copy: a throwaway URLconf, selected per test with
`@pytest.mark.urls(...)`.

```python
# apps/articles/tests/test_api.py
import pytest

from apps.articles.models import Article

pytestmark = pytest.mark.django_db


def test_create_article(auth_client, user):
    response = auth_client.post("/api/v1/articles/", {"title": "Hello", "body": "World"})

    assert response.status_code == 201
    assert Article.objects.get(public_id=response.data["public_id"]).owner_id == user.pk


def test_list_does_not_run_per_row_queries(auth_client, django_assert_max_num_queries):
    with django_assert_max_num_queries(5):
        auth_client.get("/api/v1/articles/")
```

The root `conftest.py` provides `api_client`, `user`, `auth_client` and the autouse `fetch_raise` fixture
(lazy relation loads raise `FieldFetchBlocked`; opt out with `@pytest.mark.lazy_fetch`). Build users with
`apps.accounts.tests.factories.UserFactory`. Keep the schema honest with
`uv run python manage.py spectacular --validate --fail-on-warn --file $TMPDIR/schema.yml`.
