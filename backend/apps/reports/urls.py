"""Addresses under /api/: reports/, reports/mine/, reports/verified/, reports/<id>/verify/ and so on."""
from rest_framework.routers import DefaultRouter

from .views import HazardReportViewSet

router = DefaultRouter()
router.include_root_view = False
router.register("reports", HazardReportViewSet, basename="report")

urlpatterns = router.urls
