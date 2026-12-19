"""Hazard reports sent by citizens (with GPS location and up to 3 photos).

A report is NOT a warning. Staff review it; only a VERIFIED report can become a DRAFT alert,
and that draft still needs the normal approve and publish steps (decision D5).
Status changes are done only through services.py.

Privacy (decision D8): the location is the point the citizen reported from, captured only
when they submit. Photos are cleaned of all metadata (photos.py) and never shown publicly.
"""
import uuid

from django.conf import settings
from django.contrib.gis.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.alerts.models import Alert
from apps.geo.models import Ward


class HazardReport(models.Model):
    class HazardType(models.TextChoices):
        FLOOD = "FLOOD", _("Flood")
        LANDSLIDE = "LANDSLIDE", _("Landslide")
        HEAVY_RAIN = "HEAVY_RAIN", _("Heavy rain")
        ROAD_BLOCKED = "ROAD_BLOCKED", _("Road blocked")
        OTHER = "OTHER", _("Other")

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", _("Submitted")
        UNDER_REVIEW = "UNDER_REVIEW", _("Under review")
        VERIFIED = "VERIFIED", _("Verified")
        REJECTED = "REJECTED", _("Rejected")
        DUPLICATE = "DUPLICATE", _("Duplicate")

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("reporter"), on_delete=models.PROTECT,
        related_name="hazard_reports",
    )
    hazard_type = models.CharField(_("hazard"), max_length=20, choices=HazardType)
    description = models.TextField(_("description"), max_length=2000, blank=True)
    location = models.PointField(_("location"), srid=4326)
    location_accuracy_m = models.FloatField(
        _("location accuracy (m)"), null=True, blank=True, help_text=_("From the phone's GPS, if it gave one.")
    )
    # Set by services.submit_report from the location. Empty = outside the pilot wards
    # (the report is still accepted, and flagged in the dashboard).
    ward = models.ForeignKey(
        Ward, verbose_name=_("ward"), on_delete=models.SET_NULL, null=True, blank=True,
        editable=False, related_name="hazard_reports",
    )
    observed_at = models.DateTimeField(_("observed at"), help_text=_("When the citizen saw the hazard."))
    # Demo / test reports. Always shown with a DEMO badge, and alerts made from them are SIMULATED.
    is_simulated = models.BooleanField(_("simulated (demo, not real)"), default=False)

    status = models.CharField(_("status"), max_length=20, choices=Status, default=Status.SUBMITTED)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("reviewed by"), on_delete=models.PROTECT,
        null=True, blank=True, related_name="hazard_reports_reviewed",
    )
    reviewed_at = models.DateTimeField(_("reviewed at"), null=True, blank=True)
    review_note = models.TextField(_("review note"), blank=True, help_text=_("Staff only. Never shown to the public."))
    duplicate_of = models.ForeignKey(
        "self", verbose_name=_("duplicate of"), on_delete=models.SET_NULL, null=True, blank=True,
        related_name="duplicates",
    )
    # The DRAFT alert staff made from this report (services.create_draft_alert).
    alert = models.ForeignKey(
        Alert, verbose_name=_("alert made from this report"), on_delete=models.SET_NULL,
        null=True, blank=True, related_name="source_reports",
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "observed_at"])]
        constraints = [
            # The database itself keeps these rules, whatever code path saves a report.
            models.CheckConstraint(
                condition=~Q(status="DUPLICATE") | Q(duplicate_of__isnull=False),
                name="duplicate_report_names_original",
                violation_error_message=_("A DUPLICATE report must say which report it repeats."),
            ),
            models.CheckConstraint(
                condition=~Q(duplicate_of=F("id")),
                name="report_not_duplicate_of_itself",
                violation_error_message=_("A report cannot be a duplicate of itself."),
            ),
        ]

    def __str__(self):
        label = f"#{self.pk} {self.hazard_type} [{self.status}]"
        if self.is_simulated:
            label += " [SIMULATED - not real]"
        return label


def photo_path(instance, filename):
    """reports/2026/12/<random>.jpg: never the citizen's own file name (it may contain their name)."""
    return f"reports/{timezone.now():%Y/%m}/{uuid.uuid4().hex}.jpg"


def thumbnail_path(instance, filename):
    return f"reports/thumbs/{timezone.now():%Y/%m}/{uuid.uuid4().hex}.jpg"


class ReportPhoto(models.Model):
    """One cleaned photo (always JPEG, no metadata) and its small thumbnail. Private: served only
    to staff and to the reporter, through the API."""

    report = models.ForeignKey(HazardReport, verbose_name=_("report"), on_delete=models.CASCADE, related_name="photos")
    image = models.FileField(_("photo"), upload_to=photo_path)
    thumbnail = models.FileField(_("thumbnail"), upload_to=thumbnail_path)
    width = models.PositiveIntegerField(_("width (px)"))
    height = models.PositiveIntegerField(_("height (px)"))
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Photo {self.pk} of report #{self.report_id}"

    def delete_files(self):
        """Remove the two files from disk (deleting the row alone leaves them behind)."""
        for field in (self.image, self.thumbnail):
            if field:
                field.delete(save=False)


def delete_reports(reports):
    """Delete reports together with their photo files. Used only by the clean-up of test data
    (e2e_check, purge_e2e_data, simulate_report --clear). Real reports are never deleted."""
    for photo in ReportPhoto.objects.filter(report__in=reports):
        photo.delete_files()
    # Duplicates first: a DUPLICATE report must always point at its original (constraint above),
    # so the original may only go once nothing in the database still points at it.
    reports.filter(duplicate_of__isnull=False).delete()
    reports.delete()
