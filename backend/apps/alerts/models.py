"""Warnings sent to people in one or more wards, in Nepali and English.

Status changes (approve, publish, cancel) are done only through services.py.
"""
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.geo.models import Ward


class AlertQuerySet(models.QuerySet):
    def active(self):
        """Alerts people should see now: published and not yet expired.

        A cancelled alert has status CANCELLED, so it is never PUBLISHED and never active.
        """
        return self.filter(status=Alert.Status.PUBLISHED, expires_at__gt=timezone.now())

    def open(self):
        """Alerts that still matter: drafts and approved alerts that can still go out, and active ones.

        Together with history() this splits every alert into exactly one of the two lists.
        """
        return self.exclude(status=Alert.Status.CANCELLED).filter(expires_at__gt=timezone.now())

    def history(self):
        """Alerts that are finished: cancelled, or past their expiry time (whatever the status)."""
        return self.filter(Q(status=Alert.Status.CANCELLED) | Q(expires_at__lte=timezone.now()))


class Alert(models.Model):
    class Hazard(models.TextChoices):
        FLOOD = "FLOOD", _("Flood")
        LANDSLIDE = "LANDSLIDE", _("Landslide")
        HEAVY_RAIN = "HEAVY_RAIN", _("Heavy rain")
        OTHER = "OTHER", _("Other")

    class Severity(models.TextChoices):
        LOW = "LOW", _("Low")
        MODERATE = "MODERATE", _("Moderate")
        HIGH = "HIGH", _("High")
        CRITICAL = "CRITICAL", _("Critical")

    class SourceType(models.TextChoices):
        """Where the alert came from. Always shown to the public (decision D4)."""

        OFFICIAL = "OFFICIAL", _("Official (e.g. DHM, BIPAD)")
        ADMIN = "ADMIN", _("Issued by system staff")
        AUTO_THRESHOLD = "AUTO_THRESHOLD", _("Automatic (threshold crossed)")
        COMMUNITY = "COMMUNITY", _("Community report")
        SIMULATED = "SIMULATED", _("Simulated (demo, not real)")

    class Status(models.TextChoices):
        DRAFT = "DRAFT", _("Draft")
        APPROVED = "APPROVED", _("Approved")
        PUBLISHED = "PUBLISHED", _("Published")
        CANCELLED = "CANCELLED", _("Cancelled")

    # What people read, in both languages.
    title_en = models.CharField(_("title (English)"), max_length=200)
    title_ne = models.CharField(_("title (Nepali)"), max_length=200)
    message_en = models.TextField(_("message (English)"))
    message_ne = models.TextField(_("message (Nepali)"))
    instructions_en = models.TextField(_("what to do (English)"))
    instructions_ne = models.TextField(_("what to do (Nepali)"))

    hazard = models.CharField(_("hazard"), max_length=20, choices=Hazard)
    severity = models.CharField(_("severity"), max_length=10, choices=Severity)

    source_type = models.CharField(_("source type"), max_length=20, choices=SourceType)
    source_name = models.CharField(
        _("source name"), max_length=200, blank=True, help_text=_("Required for OFFICIAL alerts, e.g. DHM.")
    )
    source_url = models.URLField(
        _("source link"), blank=True, help_text=_("Required for OFFICIAL alerts: where the official notice is.")
    )

    status = models.CharField(_("status"), max_length=10, choices=Status, default=Status.DRAFT)
    wards = models.ManyToManyField(Ward, verbose_name=_("wards"), related_name="alerts")

    # Empty created_by means the system made it (e.g. the threshold engine, later).
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("created by"), on_delete=models.PROTECT,
        null=True, blank=True, related_name="alerts_created",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("approved by"), on_delete=models.PROTECT,
        null=True, blank=True, related_name="alerts_approved",
    )
    approved_at = models.DateTimeField(_("approved at"), null=True, blank=True)
    published_at = models.DateTimeField(_("published at"), null=True, blank=True)
    expires_at = models.DateTimeField(_("expires at"))
    cancelled_reason = models.TextField(_("reason for cancelling"), blank=True)
    supersedes = models.ForeignKey(
        "self", verbose_name=_("replaces alert"), on_delete=models.SET_NULL,
        null=True, blank=True, related_name="superseded_by",
        help_text=_("An earlier alert that this one updates or replaces."),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    objects = AlertQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            # Nobody can label an alert OFFICIAL without saying where it came from.
            # The database itself enforces this, so no code path can skip it.
            models.CheckConstraint(
                condition=~Q(source_type="OFFICIAL") | (~Q(source_name="") & ~Q(source_url="")),
                name="official_alert_has_source",
                violation_error_message=_("An OFFICIAL alert needs a source name and a source link."),
            ),
        ]

    def __str__(self):
        label = f"[{self.status}] {self.title_en}"
        if self.source_type == self.SourceType.SIMULATED:
            label += " [SIMULATED - not real]"
        return label

    @property
    def is_active(self):
        return self.status == self.Status.PUBLISHED and self.expires_at > timezone.now()
