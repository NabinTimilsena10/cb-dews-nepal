"""Admin pages for hazard reports: for looking things up. Status changes go through the API
(services.py), so they are checked and audit-logged; here the status fields are read-only.
Photos are not shown here (they are private and served only through the API)."""
from django.contrib import admin
from django.utils.html import format_html

from .models import HazardReport, ReportPhoto


class ReportPhotoInline(admin.TabularInline):
    model = ReportPhoto
    fields = ["image", "width", "height", "created_at"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False  # photos come only through the API, which cleans them


@admin.register(HazardReport)
class HazardReportAdmin(admin.ModelAdmin):
    list_display = ["id", "hazard_type", "status", "simulated", "ward", "observed_at", "reporter"]
    list_filter = ["status", "hazard_type", "is_simulated", "ward"]
    search_fields = ["description", "reporter__full_name", "reporter__phone"]
    date_hierarchy = "observed_at"
    inlines = [ReportPhotoInline]
    readonly_fields = [
        "reporter", "hazard_type", "description", "location", "location_accuracy_m", "ward", "observed_at",
        "is_simulated", "status", "reviewed_by", "reviewed_at", "review_note", "duplicate_of", "alert",
        "created_at", "updated_at",
    ]
    fields = readonly_fields

    @admin.display(description="Simulated", ordering="is_simulated")
    def simulated(self, report):
        if report.is_simulated:
            return format_html('<strong style="color:#b45309">⚠ SIMULATED</strong>')
        return ""

    def has_add_permission(self, request):
        return False  # reports come from citizens through the API
