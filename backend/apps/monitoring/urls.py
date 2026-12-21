"""Addresses under /api/monitoring/."""
from django.urls import path

from .views import AcknowledgeRun, MonitoringPointList, ReadingList

urlpatterns = [
    path("points/", MonitoringPointList.as_view(), name="monitoring-points"),
    path("readings/", ReadingList.as_view(), name="monitoring-readings"),
    path("ingestion-runs/<int:pk>/acknowledge/", AcknowledgeRun.as_view(), name="ingestion-acknowledge"),
]
