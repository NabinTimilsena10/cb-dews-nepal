"""Admin pages for monitoring points, readings and ingestion runs.

Readings and runs are written only by the system (Open-Meteo download or simulate_rain),
so in the admin they can be viewed and filtered but not added or edited. This stops
anyone typing a value that would look like real MODELLED data.
"""
from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from apps.geo.admin import POKHARA_MAP

from .models import IngestionRun, MonitoringPoint, Reading


class ViewOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(MonitoringPoint)
class MonitoringPointAdmin(GISModelAdmin):
    gis_widget_kwargs = POKHARA_MAP
    list_display = ["name", "ward", "is_active", "updated_at"]
    list_filter = ["is_active", "ward"]
    search_fields = ["name"]
    # The ward is worked out from the map location, so it is shown but cannot be typed.
    readonly_fields = ["ward", "created_at", "updated_at"]
    list_select_related = ["ward"]


@admin.register(Reading)
class ReadingAdmin(ViewOnlyAdmin):
    list_display = ["observed_at", "point", "rainfall_mm", "source", "is_forecast", "updated_at"]
    list_filter = ["source", "point", "is_forecast"]
    date_hierarchy = "observed_at"
    ordering = ["-observed_at", "point"]
    list_select_related = ["point"]


@admin.register(IngestionRun)
class IngestionRunAdmin(ViewOnlyAdmin):
    list_display = ["started_at", "source", "status", "records_saved", "finished_at"]
    list_filter = ["status", "source"]
