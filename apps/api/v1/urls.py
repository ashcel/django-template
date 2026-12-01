"""Version 1 of the public API.

Every viewset is registered on a single ``DefaultRouter``; adding an endpoint is
one ``router.register()`` line. Pass ``basename`` explicitly — the viewsets here
build their queryset lazily, so the router cannot infer one.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.api.v1.apis.account import AccountAPI, AuthAPI, SocialLinkAPI, SocialPlatformAPI

router = DefaultRouter()

# Authentication and profile.
router.register("auth", AuthAPI, basename="auth")
router.register("account", AccountAPI, basename="account")

# Worked BaseREST / ReadOnlyREST examples — delete them once you have your own.
router.register("social-links", SocialLinkAPI, basename="social-link")
router.register("social-platforms", SocialPlatformAPI, basename="social-platform")

urlpatterns = [
    path("", include(router.urls)),
]
