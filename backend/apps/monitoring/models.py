"""Weather monitoring: places we watch, rainfall readings at those places, and a record
of every data download (ingestion run).

Times are stored in UTC (Django does this) and shown in Nepal time.
"""
from django.conf import settings
from django.contrib.gis.db import models
from django.core.validators import MaxValueValidator, MinValueValidator
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.geo.models import Ward

# The world record for one hour is about 305 mm. Anything above this is a data error.
MAX_RAINFALL_MM_PER_HOUR = 500


class ReadingSource(models.TextChoices):
    """Where a reading came from. Same names as geo.DataSource.

    MODELLED = calculated by a weather model (Open-Meteo), not measured by a rain gauge.
    SIMULATED = demo data typed in with the simulate_rain command, never real.
    """

    MODELLED = "MODELLED", _("Modelled (Open-Meteo)")
    SIMULATED = "SIMULATED", _("Simulated (demo, not real)")


class MonitoringPoint(models.Model):
    """A place whose rainfall we collect, e.g. the centre of a pilot ward."""

    name = models.CharField(_("name"), max_length=100, unique=True)
    location = models.PointField(_("location"), srid=4326)
    # Filled in by save() from the location. Empty if the point is outside every ward.
    ward = models.ForeignKey(
        Ward,
        verbose_name=_("ward"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="monitoring_points",
    )
    is_active = models.BooleanField(_("active"), default=True, help_text=_("Inactive points are not downloaded."))
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Always recalculate, so moving the point on the map also updates its ward.
        # Test wards count too: their points feed the risk engine for e2e_check and simulate_rain
        # (SIMULATED rain only: the Open-Meteo download skips them, see services.ingest_open_meteo).
        self.ward = Ward.containing(self.location, include_test=True)
        super().save(*args, **kwargs)


class Reading(models.Model):
    """Rainfall at one point for one hour.

    observed_at is the END of the hour: rainfall_mm at 14:00 is the rain that fell from
    13:00 to 14:00 (this is how Open-Meteo defines hourly precipitation).
    is_forecast = True when the hour was still in the future when we saved it.
    """

    point = models.ForeignKey(MonitoringPoint, verbose_name=_("point"), on_delete=models.CASCADE, related_name="readings")
    source = models.CharField(_("source"), max_length=10, choices=ReadingSource)
    observed_at = models.DateTimeField(_("hour ending at"))
    rainfall_mm = models.FloatField(
        _("rainfall (mm in the hour)"),
        validators=[MinValueValidator(0), MaxValueValidator(MAX_RAINFALL_MM_PER_HOUR)],
    )
    is_forecast = models.BooleanField(_("forecast"), default=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["point", "observed_at"]
        constraints = [
            # Downloading the same hour again updates the row instead of adding a copy.
            models.UniqueConstraint(
                fields=["point", "source", "observed_at", "is_forecast"], name="unique_reading_per_hour"
            )
        ]
        indexes = [models.Index(fields=["point", "observed_at"])]

    def __str__(self):
        label = f"{self.point} {timezone.localtime(self.observed_at):%Y-%m-%d %H:%M}: {self.rainfall_mm} mm"
        if self.is_forecast:
            label += " (forecast)"
        if self.source == ReadingSource.SIMULATED:
            label += " [SIMULATED]"
        return label


class IngestionRun(models.Model):
    """One attempt to download data. Shows "last updated" and how reliable downloading is.

    A FAILED or PARTIAL run can be acknowledged by an AUTHORITY or ADMIN (services.
    acknowledge_run): "someone has looked at this". It is never deleted; it then no longer
    counts as an open problem on the dashboard.
    """

    class Status(models.TextChoices):
        RUNNING = "RUNNING", _("Running")  # stays RUNNING if the worker died mid-way
        SUCCESS = "SUCCESS", _("Success")
        PARTIAL = "PARTIAL", _("Partial (some points or values failed)")
        FAILED = "FAILED", _("Failed (nothing saved)")

    source = models.CharField(_("source"), max_length=10, choices=ReadingSource)
    started_at = models.DateTimeField(_("started at"), auto_now_add=True)
    finished_at = models.DateTimeField(_("finished at"), null=True, blank=True)
    status = models.CharField(_("status"), max_length=10, choices=Status, default=Status.RUNNING)
    records_saved = models.PositiveIntegerField(_("readings saved"), default=0)
    error = models.TextField(_("errors"), blank=True)
    acknowledged_at = models.DateTimeField(_("acknowledged at"), null=True, blank=True)
    # SET_NULL: removing a (test) account keeps the acknowledgement; the audit log keeps the name.
    acknowledged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("acknowledged by"), on_delete=models.SET_NULL,
        null=True, blank=True, related_name="+",
    )
    acknowledgement_note = models.TextField(_("acknowledgement note"), blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(acknowledged_at__isnull=True) | models.Q(status__in=["FAILED", "PARTIAL"]),
                name="only_problem_runs_acknowledged",
                violation_error_message=_("Only FAILED or PARTIAL runs can be acknowledged."),
            ),
        ]

    def __str__(self):
        return f"{self.get_source_display()} {timezone.localtime(self.started_at):%Y-%m-%d %H:%M}: {self.status}"
