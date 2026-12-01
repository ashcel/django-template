# Adding a New App — Step by Step

This guide walks through adding a new Django app ("articles") to the template,
using the existing `accounts` and `api` apps as reference.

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
    "apps.accounts",
    "apps.api",
    "apps.media",
    "apps.theme",
    "apps.articles",     # <-- add
]
```

## 3. Model — always subclass BaseModel

```python
# apps/articles/models.py
from django.db import models
from config.models import BaseModel


class Article(BaseModel):
    title = models.CharField(max_length=150)
    body = models.TextField()
    published_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.title
```

`BaseModel` gives you `uid` (public UUID string, `db_index=True`),
`created_on`/`updated_on` (auto), and an optional `actor` FK to `auth.User`.

For richer models, subclass `BaseSharedFieldsModel` or `SharedFieldsModel`:
- `BaseSharedFieldsModel` adds `title`, `description` (Markdown rendered field),
  `description_rendered`, `description_text`
- `SharedFieldsModel` adds `start_date`/`end_date` + FK to `Category`

Both are in `config/models.py`.

## 4. Migration

```bash
python manage.py makemigrations
python manage.py migrate
```

## 5. Admin

```python
# apps/articles/admin.py
from django.contrib import admin

from apps.articles.models import Article


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["uid", "title", "created_on"]
    readonly_fields = ["uid", "created_on", "updated_on"]
```

## 6. Serializer — subclass BaseModelSerializer

```python
# apps/api/v1/serializers/article.py
from rest_framework import serializers

from apps.api.v1.serializers.base import BaseModelSerializer
from apps.articles.models import Article


class ArticleSerializer(BaseModelSerializer):
    class Meta(BaseModelSerializer.Meta):
        model = Article
        fields = BaseModelSerializer.Meta.fields + [
            "title", "body", "published_at",
        ]


class ArticleListSerializer(BaseModelSerializer):
    """Lighter version for list views."""
    class Meta(BaseModelSerializer.Meta):
        model = Article
        fields = ["uid", "title", "created_on"]

```

**Why `BaseModelSerializer`?**
- Exposes `uid`, `created_on`, `updated_on` read-only automatically
- `uid` serializes as a plain string, not a full REST Framework hyperlink
- Consistent output shape across all endpoints

## 7. Viewset — subclass BaseREST

```python
# apps/api/v1/apis/article.py
from apps.api.base_rest import BaseREST
from apps.api.v1.serializers.article import ArticleSerializer, ArticleListSerializer
from apps.articles.models import Article


class ArticleAPI(BaseREST):
    model = Article
    serializer_class = ArticleSerializer
    list_serializer_class = ArticleListSerializer  # optional, lighter for list()
    REQUIRES_AUTH = True
    owner_field = "actor"          # auto-stamps request.user on create
    search_fields = ["title", "body"]
    ordering_fields = ["created_on", "updated_on", "title"]
    ordering = ["-created_on"]

    def get_queryset(self):
        # Only return the user's own articles
        return super().get_queryset().filter(actor=self.request.user)
```

Endpoints produced automatically:

| Method | Path | Action |
|--------|------|--------|
| GET | `/api/v1/articles/` | list (paginated, searchable, orderable) |
| POST | `/api/v1/articles/` | create (with `actor` auto-filled) |
| GET | `/api/v1/articles/{uid}/` | retrieve |
| PUT | `/api/v1/articles/{uid}/` | update (full) |
| PATCH | `/api/v1/articles/{uid}/` | partial update |
| DELETE | `/api/v1/articles/{uid}/` | destroy |

**Need read-only?** Use `ReadOnlyREST` instead — list + retrieve only.

**Need Django Form validation?** Use `FormBasedREST` and set `form_class`.
See `apps/api/base_rest.py` for the full signature.

## 8. Wire the router

```python
# apps/api/v1/urls.py
from apps.api.v1.apis.article import ArticleAPI

router.register("articles", ArticleAPI, basename="article")
```

That's it. Every route works immediately:
```json
GET /api/v1/articles/?search=django&ordering=title
→ {"count": 2, "next": null, "previous": null, "results": [...]}
```

## 9. Add filters (optional)

```python
# apps/api/v1/filters/article.py
import django_filters

from apps.articles.models import Article


class ArticleFilter(django_filters.FilterSet):
    published = django_filters.BooleanFilter(field_name="published_at", lookup_expr="isnull", exclude=True)

    class Meta:
        model = Article
        fields = {
            "published_at": ["exact", "year", "month", "day"],
        }
```

Then wire it in the viewset:

```python
class ArticleAPI(BaseREST):
    ...
    filterset_class = ArticleFilter
```

## 10. Tests

```python
# apps/api/v1/tests/test_article.py
import pytest
from rest_framework import status


@pytest.mark.django_db
def test_create_article(auth_client):
    payload = {"title": "Hello", "body": "World"}
    resp = auth_client.post("/api/v1/articles/", payload)
    assert resp.status_code == status.HTTP_201_CREATED
    assert resp.json()["title"] == "Hello"
```

The `conftest.py` in the project root provides `api_client` and `auth_client` fixtures.

## Barrel file pattern

Keep `apis/__init__.py` and `serializers/__init__.py` clean:

```python
# apps/api/v1/apis/__init__.py
from apps.api.v1.apis.article import ArticleAPI

__all__ = ["ArticleAPI"]
```

Then in `urls.py`:

```python
from apps.api.v1.apis import ArticleAPI
```
