"""Addresses under /api/dashboard/."""
from django.urls import path

from .views import Overview, WardRainfall

urlpatterns = [
    path("overview/", Overview.as_view(), name="dashboard-overview"),
    path("rainfall/", WardRainfall.as_view(), name="dashboard-rainfall"),
]
