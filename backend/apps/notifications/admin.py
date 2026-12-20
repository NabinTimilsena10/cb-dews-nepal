"""Admin pages for devices, SMS recipients and deliveries. Devices and deliveries are view-only
records: devices come from the app and deliveries from the sending tasks, so nobody edits them
by hand. SMS recipients are normally managed in the dashboard ("SMS recipients")."""
from django.contrib import admin

from .models import AlertDelivery, Device, ReportNotification, SmsRecipient


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ["__str__", "push_id_type", "platform", "language", "ward_list", "user", "is_active", "last_seen"]
    list_filter = ["is_active", "push_id_type", "platform", "language", "wards"]
    readonly_fields = ["push_id", "push_id_type", "platform", "user", "language", "wards", "last_seen", "created_at"]
    fields = readonly_fields + ["is_active"]  # staff may only switch a device off or on

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user").prefetch_related("wards")

    @admin.display(description="Wards")
    def ward_list(self, device):
        return ", ".join(ward.name_en for ward in device.wards.all())

    def has_add_permission(self, request):
        return False


@admin.register(SmsRecipient)
class SmsRecipientAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "language", "role_note", "consent_given_on", "is_test", "is_active"]
    list_filter = ["is_active", "is_test", "language", "wards"]
    search_fields = ["name", "phone", "role_note"]
    readonly_fields = ["added_by", "created_at", "updated_at"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.added_by = request.user
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False  # switch off instead (is_active), so the delivery history stays


@admin.register(AlertDelivery)
class AlertDeliveryAdmin(admin.ModelAdmin):
    list_display = ["alert", "channel", "device", "sms_recipient", "status", "sms_parts", "attempts", "sent_at", "short_error"]
    list_filter = ["status", "channel"]
    list_select_related = ["alert", "device", "sms_recipient"]
    search_fields = ["provider_ref", "error"]
    date_hierarchy = "created_at"

    @admin.display(description="Error")
    def short_error(self, delivery):
        return delivery.error[:80]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReportNotification)
class ReportNotificationAdmin(admin.ModelAdmin):
    """Read-only, like AlertDelivery: the pushes telling reporters their report was decided."""

    list_display = ["report", "report_status", "device", "status", "attempts", "sent_at"]
    list_filter = ["status", "report_status"]
    list_select_related = ["report", "device"]
    search_fields = ["provider_ref", "error"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
