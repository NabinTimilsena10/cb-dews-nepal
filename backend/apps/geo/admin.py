"""Admin pages for wards and evacuation centres, with an OpenStreetMap map to draw on."""
from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import EvacuationCentre, Ward

# Open the map over Pokhara instead of the whole world.
POKHARA_MAP = {"attrs": {"default_lat": 28.21, "default_lon": 83.98, "default_zoom": 13}}


@admin.register(Ward)
class WardAdmin(GISModelAdmin):
    gis_widget_kwargs = POKHARA_MAP
    list_display = ["name_en", "name_ne", "ward_number", "municipality", "is_pilot", "data_source"]
    list_filter = ["is_pilot", "data_source", "municipality"]
    search_fields = ["name_en", "name_ne", "municipality"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(EvacuationCentre)
class EvacuationCentreAdmin(GISModelAdmin):
    gis_widget_kwargs = POKHARA_MAP
    list_display = ["name_en", "name_ne", "ward", "capacity", "is_active", "data_source"]
    list_filter = ["is_active", "data_source", "ward"]
    search_fields = ["name_en", "name_ne", "facilities"]
    # The ward is worked out from the map location, so it is shown but cannot be typed.
    readonly_fields = ["ward", "created_at", "updated_at"]
    list_select_related = ["ward"]
