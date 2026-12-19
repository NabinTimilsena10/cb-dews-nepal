"""Addresses under /api/risk/."""
from django.urls import path

from .views import CurrentRisk, RiskHistory

urlpatterns = [
    path("current/", CurrentRisk.as_view(), name="risk-current"),
    path("history/", RiskHistory.as_view(), name="risk-history"),
]
