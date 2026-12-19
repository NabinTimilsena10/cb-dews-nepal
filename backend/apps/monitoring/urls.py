"""Addresses under /api/monitoring/."""
from django.urls import path

from .views import MonitoringPointList, ReadingList

urlpatterns = [
    path("points/", MonitoringPointList.as_view(), name="monitoring-points"),
    path("readings/", ReadingList.as_view(), name="monitoring-readings"),
]
