"""Admin pages for alerts.

Drafts can be written and edited here. Status changes (approve, publish, cancel) go
through the API, which uses services.py, so every change is checked and audit-logged.
Once an alert is no longer a draft, every field is read-only here.
"""
from django.contrib import admin
from django.db.models import Count, Q
from django.urls import reverse
from django.utils.html import format_html

from apps.audit.models import log_action

from .models import Alert

STATUS_FIELDS = [
    "status", "created_by", "approved_by", "approved_at", "published_at",
    "cancelled_reason", "created_at", "updated_at",
]


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = [
        "title_en", "source_label", "severity", "hazard", "status", "deliveries", "expires_at", "created_at",
    ]
    list_filter = ["status", "severity", "hazard", "source_type"]
    search_fields = ["title_en", "title_ne", "message_en", "source_name"]
    filter_horizontal = ["wards"]
    raw_id_fields = ["supersedes"]
    date_hierarchy = "created_at"
    fieldsets = [
        ("Content (English)", {"fields": ["title_en", "message_en", "instructions_en"]}),
        ("Content (Nepali)", {"fields": ["title_ne", "message_ne", "instructions_ne"]}),
        ("Hazard and area", {"fields": ["hazard", "severity", "wards", "expires_at", "supersedes"]}),
        ("Source", {"fields": ["source_type", "source_name", "source_url"]}),
        ("Status (changed through the API only)", {"fields": STATUS_FIELDS}),
        ("Deliveries", {"fields": ["deliveries"]}),
    ]

    def get_queryset(self, request):
        # Count each alert's deliveries by status in the same database query.
        def count(status):
            return Count("deliveries", filter=Q(deliveries__status=status))

        return super().get_queryset(request).annotate(
            sent_count=count("SENT"), failed_count=count("FAILED"), queued_count=count("QUEUED")
        )

    @admin.display(description="Deliveries (sent / failed / queued)")
    def deliveries(self, alert):
        """Counts, linking to the list of this alert's deliveries."""
        url = reverse("admin:notifications_alertdelivery_changelist") + f"?alert__id__exact={alert.pk}"
        return format_html(
            '<a href="{}">{} sent / {} failed / {} queued</a>',
            url, alert.sent_count, alert.failed_count, alert.queued_count,
        )

    @admin.display(description="Source", ordering="source_type")
    def source_label(self, alert):
        if alert.source_type == Alert.SourceType.SIMULATED:
            return format_html('<strong style="color:#b45309">⚠ SIMULATED (demo, not real)</strong>')
        return alert.get_source_type_display()

    def get_readonly_fields(self, request, obj=None):
        if obj is not None and obj.status != Alert.Status.DRAFT:
            # Approved, published or cancelled: the text people received must not change.
            return [field.name for field in Alert._meta.fields] + ["wards", "deliveries"]
        return STATUS_FIELDS + ["deliveries"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
            obj.status = Alert.Status.DRAFT
        super().save_model(request, obj, form, change)
        action = "alert.update" if change else "alert.create"
        log_action(request.user, action, obj, {"via": "admin", "fields": form.changed_data})

    def has_delete_permission(self, request, obj=None):
        return False  # alerts are cancelled with a reason, never deleted
