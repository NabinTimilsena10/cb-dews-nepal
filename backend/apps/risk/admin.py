"""Admin pages for thresholds (editable, every change audit-logged) and risk assessments
(view only: they are written by the engine)."""
from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from apps.audit.models import log_action

from .models import RiskAssessment, Threshold


@admin.register(Threshold)
class ThresholdAdmin(admin.ModelAdmin):
    list_display = ["hazard", "metric", "ward_label", "moderate_mm", "high_mm", "critical_mm", "is_active", "updated_at"]
    list_filter = ["is_active", "hazard", "metric", "ward"]
    readonly_fields = ["created_at", "updated_at"]

    @admin.display(description="Ward", ordering="ward")
    def ward_label(self, threshold):
        return threshold.ward.name_en if threshold.ward else "Default (all wards)"

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        action = "risk.threshold_update" if change else "risk.threshold_create"
        changes = {field: str(form.cleaned_data.get(field)) for field in form.changed_data}
        log_action(request.user, action, obj, {"via": "admin", "changes": changes})

    def has_delete_permission(self, request, obj=None):
        return False  # untick "active" instead, so old assessments still make sense


@admin.register(RiskAssessment)
class RiskAssessmentAdmin(admin.ModelAdmin):
    list_display = ["assessed_at", "ward", "hazard", "level", "data_source", "data_until", "alert_link"]
    list_filter = ["level", "hazard", "data_source", "ward", ("alert", admin.EmptyFieldListFilter)]
    date_hierarchy = "assessed_at"
    list_select_related = ["ward", "alert"]

    @admin.display(description="Automatic draft alert")
    def alert_link(self, assessment):
        if assessment.alert is None:
            return "-"
        url = reverse("admin:alerts_alert_change", args=[assessment.alert.pk])
        return format_html('<a href="{}">#{} ({})</a>', url, assessment.alert.pk, assessment.alert.status)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
