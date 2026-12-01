"""API entry point — mounted at ``/api/`` by ``config.urls``.

Versions live side by side. When v1 has to break, add ``apps/api/v2/`` and
another ``path()`` below; existing clients keep working.
"""

from django.urls import include, path

app_name = "api"

urlpatterns = [
    path("v1/", include(("apps.api.v1.urls", "v1"), namespace="v1")),
]
