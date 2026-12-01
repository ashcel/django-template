"""Version 1 of the public API.

Register each app's viewsets on the router with an explicit ``basename`` (the viewsets build their
queryset lazily, so the router cannot infer one)::

    router.register("articles", ArticleAPI, basename="article")

Accounts mounts ``auth/*`` and ``me/``; other apps add their endpoints as they arrive.
"""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from apps.accounts.views import MeView
from apps.notes.views import NoteAPI

router = SimpleRouter()
router.register("notes", NoteAPI, basename="note")  # example resource

urlpatterns = [
    path("auth/", include("apps.accounts.urls")),
    path("me/", MeView.as_view(), name="me"),
    path("", include(router.urls)),
]
