"""Mounted by ``apps.api.v1.urls`` when ``apps.media`` is installed."""

from rest_framework.routers import SimpleRouter

from apps.media.views import MediaAPI

router = SimpleRouter()
router.register("media", MediaAPI, basename="media")

urlpatterns = router.urls
