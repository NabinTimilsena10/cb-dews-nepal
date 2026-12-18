"""Addresses under /api/: alerts/, alerts/active/, alerts/<id>/approve/ and so on."""
from rest_framework.routers import DefaultRouter

from .views import AlertViewSet

router = DefaultRouter()
router.include_root_view = False
router.register("alerts", AlertViewSet, basename="alert")

urlpatterns = router.urls
