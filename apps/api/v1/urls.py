"""Version 1 of the public API.

Register each app's viewsets on the router with an explicit ``basename`` (the viewsets build their
queryset lazily, so the router cannot infer one)::

    router.register("articles", ArticleAPI, basename="article")

Endpoints appear here as apps add them (auth flows arrive with M4).
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

router = SimpleRouter()

urlpatterns = [
    path("", include(router.urls)),
]
