"""API entry point, mounted at ``/api/`` by ``config.urls``.

Versions live side by side. When v1 has to break, add ``apps/api/v2/`` and another ``path()`` below;
existing clients keep working.
"""

from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.api.permissions import SchemaAccess

app_name = "api"

urlpatterns = [
    path("schema/", SpectacularAPIView.as_view(permission_classes=[SchemaAccess]), name="schema"),
    path(
        "docs/",
        SpectacularSwaggerView.as_view(url_name="api:schema", permission_classes=[SchemaAccess]),
        name="docs",
    ),
    path("v1/", include(("apps.api.v1.urls", "v1"), namespace="v1")),
]
