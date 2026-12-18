"""Addresses under /api/: wards/ and evacuation-centres/."""
from rest_framework.routers import DefaultRouter

from .views import EvacuationCentreViewSet, WardViewSet

router = DefaultRouter()
router.include_root_view = False  # no extra /api/ index page
router.register("wards", WardViewSet, basename="ward")
router.register("evacuation-centres", EvacuationCentreViewSet, basename="evacuation-centre")

urlpatterns = router.urls
