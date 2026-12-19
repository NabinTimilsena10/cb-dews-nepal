"""Risk thresholds and the results of the risk engine.

A Threshold says, for one hazard and one rainfall metric, from how many mm the risk is
MODERATE, HIGH or CRITICAL. A RiskAssessment is one result of the engine (engine.py) for
one ward and hazard at one moment. Thresholds are prototype assumptions: they must be
validated with DHM and local data before real use.
"""
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _

from apps.alerts.models import Alert
from apps.geo.models import Ward
from apps.monitoring.models import ReadingSource


class Hazard(models.TextChoices):
    """Same values as Alert.Hazard, so a risk can become an alert directly."""

    FLOOD = "FLOOD", _("Flood")
    LANDSLIDE = "LANDSLIDE", _("Landslide")


class Metric(models.TextChoices):
    RAIN_1H = "RAIN_1H", _("Rain in the last 1 hour")
    RAIN_3H = "RAIN_3H", _("Rain in the last 3 hours")
    RAIN_24H = "RAIN_24H", _("Rain in the last 24 hours")
    RAIN_72H = "RAIN_72H", _("Rain in the last 72 hours")
    RAIN_NEXT_6H = "RAIN_NEXT_6H", _("Forecast rain in the next 6 hours")


class Level(models.TextChoices):
    """UNKNOWN = no recent data, so we cannot say. It is never shown as LOW."""

    UNKNOWN = "UNKNOWN", _("Unknown (no recent data)")
    LOW = "LOW", _("Low")
    MODERATE = "MODERATE", _("Moderate")
    HIGH = "HIGH", _("High")
    CRITICAL = "CRITICAL", _("Critical")


# For comparing levels: a bigger number is more serious. Also works for Alert.severity,
# which uses the same names.
LEVEL_RANK = {Level.UNKNOWN: 0, Level.LOW: 1, Level.MODERATE: 2, Level.HIGH: 3, Level.CRITICAL: 4}


class Threshold(models.Model):
    """Levels start at the value: with high_mm = 50, exactly 50 mm is already HIGH."""

    ward = models.ForeignKey(
        Ward, verbose_name=_("ward"), on_delete=models.CASCADE, null=True, blank=True,
        related_name="thresholds",
        help_text=_("Empty = the default for every ward. A ward's own threshold replaces the default."),
    )
    hazard = models.CharField(_("hazard"), max_length=10, choices=Hazard)
    metric = models.CharField(_("metric"), max_length=15, choices=Metric)
    moderate_mm = models.FloatField(_("MODERATE from (mm)"), validators=[MinValueValidator(0.1)])
    high_mm = models.FloatField(_("HIGH from (mm)"), validators=[MinValueValidator(0.1)])
    critical_mm = models.FloatField(_("CRITICAL from (mm)"), validators=[MinValueValidator(0.1)])
    is_active = models.BooleanField(_("active"), default=True, help_text=_("Inactive thresholds are ignored."))
    notes = models.TextField(_("notes"), blank=True, help_text=_("Where the values come from."))
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["hazard", "metric", "ward"]
        constraints = [
            # One threshold per ward, hazard and metric, and one default (no ward) for each.
            models.UniqueConstraint(
                fields=["ward", "hazard", "metric"], condition=Q(ward__isnull=False),
                name="unique_threshold_per_ward",
            ),
            models.UniqueConstraint(
                fields=["hazard", "metric"], condition=Q(ward__isnull=True),
                name="unique_default_threshold",
            ),
            models.CheckConstraint(
                condition=Q(moderate_mm__gt=0, high_mm__gt=F("moderate_mm"), critical_mm__gt=F("high_mm")),
                name="threshold_levels_increase",
                violation_error_message=_("Values must increase: 0 < MODERATE < HIGH < CRITICAL."),
            ),
        ]

    def __str__(self):
        where = self.ward.name_en if self.ward else "all wards"
        state = "" if self.is_active else " (inactive)"
        return f"{self.hazard} {self.metric} ({where}): {self.moderate_mm}/{self.high_mm}/{self.critical_mm} mm{state}"

    def level_for(self, value_mm):
        if value_mm >= self.critical_mm:
            return Level.CRITICAL
        if value_mm >= self.high_mm:
            return Level.HIGH
        if value_mm >= self.moderate_mm:
            return Level.MODERATE
        return Level.LOW


class RiskAssessment(models.Model):
    """One result of the risk engine for one ward and hazard. Written only by the engine."""

    ward = models.ForeignKey(Ward, verbose_name=_("ward"), on_delete=models.CASCADE, related_name="risk_assessments")
    hazard = models.CharField(_("hazard"), max_length=10, choices=Hazard)
    level = models.CharField(_("level"), max_length=10, choices=Level)
    assessed_at = models.DateTimeField(_("assessed at"))
    # {"MODELLED": {"RAIN_1H": 0.4, ...}, "SIMULATED": {...}}: only sources with recent data.
    metrics = models.JSONField(_("metric values (mm)"), default=dict, blank=True)
    # [{"rule", "metric", "value", "threshold", "level", "data_source", "threshold_id"}, ...]:
    # the rules that gave this level. Empty for LOW and UNKNOWN.
    triggered_by = models.JSONField(_("triggered by"), default=list, blank=True)
    data_source = models.CharField(_("data source"), max_length=10, choices=ReadingSource)
    data_until = models.DateTimeField(
        _("latest reading used"), null=True, blank=True, help_text=_("End of the latest hour of rainfall used."),
    )
    alert = models.ForeignKey(
        Alert, verbose_name=_("automatic draft alert"), on_delete=models.SET_NULL, null=True, blank=True,
        related_name="risk_assessments",
    )

    class Meta:
        ordering = ["-assessed_at", "-id"]
        indexes = [models.Index(fields=["ward", "hazard", "-assessed_at"])]

    def __str__(self):
        label = f"{self.ward.name_en} {self.hazard}: {self.level}"
        if self.data_source == ReadingSource.SIMULATED:
            label += " [SIMULATED]"
        return label
