from django.apps import AppConfig


class DashboardConfig(AppConfig):
    """Read-only summaries for the authority dashboard. No models of its own."""

    name = "apps.dashboard"
