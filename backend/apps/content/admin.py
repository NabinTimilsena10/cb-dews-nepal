"""Admin pages for emergency numbers and safety guidelines."""
from django.contrib import admin
from django.db import models
from django.utils.translation import gettext_lazy as _

from .models import EmergencyContact, SafetyGuideline

# A link typed without http(s):// is read as https:// (Django 6 default; silences its warning).
HTTPS_LINKS = {models.URLField: {"assume_scheme": "https"}}


@admin.register(EmergencyContact)
class EmergencyContactAdmin(admin.ModelAdmin):
    formfield_overrides = HTTPS_LINKS
    list_display = ["name_en", "phone", "category", "ward", "verified_on", "source_name", "is_active", "display_order"]
    list_filter = ["category", "is_active", "ward"]
    list_editable = ["display_order"]
    search_fields = ["name_en", "name_ne", "phone"]
    readonly_fields = ["created_at", "updated_at"]
    fieldsets = [
        (None, {"fields": ["name_en", "name_ne", "category", "phone", "ward", "is_active", "display_order"]}),
        (
            _("Source (required: only add numbers checked at an official source)"),
            {"fields": ["source_name", "source_url", "verified_on"]},
        ),
        (_("History"), {"fields": ["created_at", "updated_at"]}),
    ]


@admin.register(SafetyGuideline)
class SafetyGuidelineAdmin(admin.ModelAdmin):
    formfield_overrides = HTTPS_LINKS
    list_display = ["title_en", "hazard", "phase", "order", "review_state", "version", "updated_at"]
    list_filter = ["hazard", "phase", "is_prototype"]
    search_fields = ["title_en", "title_ne", "body_en", "body_ne"]
    readonly_fields = ["version", "updated_at"]
    fieldsets = [
        (
            _("Review"),
            {
                "description": _(
                    "Guidance marked as prototype content was written for this prototype and must be "
                    "reviewed against official NDRRMA / Nepal Red Cross material before real use."
                ),
                "fields": ["is_prototype", "source_name", "source_url"],
            },
        ),
        (None, {"fields": ["hazard", "phase", "order", "title_en", "title_ne", "body_en", "body_ne"]}),
        (_("History"), {"fields": ["version", "updated_at"]}),
    ]

    @admin.display(description=_("review"), ordering="is_prototype")
    def review_state(self, guideline):
        if guideline.is_prototype:
            return _("PROTOTYPE content, to be reviewed against official NDRRMA / Nepal Red Cross material")
        return _("Reviewed")
