"""Places on the map: wards (areas) and evacuation centres (points).

All coordinates use SRID 4326 (WGS84 longitude/latitude, the same as GPS and GeoJSON).
"""
from django.contrib.gis.db import models
from django.utils.translation import gettext_lazy as _


class DataSource(models.TextChoices):
    """Where a record came from. SIMULATED records are demo data, never real."""

    OFFICIAL = "OFFICIAL", _("Official")
    SIMULATED = "SIMULATED", _("Simulated (demo, not real)")


class Ward(models.Model):
    """One ward of a municipality, with its boundary on the map."""

    name_en = models.CharField(_("name (English)"), max_length=100)
    name_ne = models.CharField(_("name (Nepali)"), max_length=100)
    ward_number = models.PositiveSmallIntegerField(_("ward number"))
    municipality = models.CharField(_("municipality"), max_length=100)
    boundary = models.MultiPolygonField(_("boundary"), srid=4326)
    is_pilot = models.BooleanField(_("pilot ward"), default=False)
    data_source = models.CharField(
        _("data source"), max_length=10, choices=DataSource, default=DataSource.OFFICIAL
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["municipality", "ward_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["municipality", "ward_number"], name="unique_ward_number_per_municipality"
            )
        ]

    def __str__(self):
        label = f"{self.name_en} ({self.municipality}, ward {self.ward_number})"
        if self.data_source == DataSource.SIMULATED:
            label += " [SIMULATED - not a real boundary]"
        return label

    @classmethod
    def containing(cls, point):
        """The ward whose boundary contains the point, or None.

        If boundaries ever overlap, the lowest id wins so the answer is always the same.
        """
        return cls.objects.filter(boundary__contains=point).order_by("id").first()


class EvacuationCentre(models.Model):
    """A safe place people can go to during a flood or landslide."""

    name_en = models.CharField(_("name (English)"), max_length=150)
    name_ne = models.CharField(_("name (Nepali)"), max_length=150)
    location = models.PointField(_("location"), srid=4326)
    # Filled in by save() from the location. Empty if the point is outside every ward.
    ward = models.ForeignKey(
        Ward,
        verbose_name=_("ward"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="evacuation_centres",
    )
    capacity = models.PositiveIntegerField(_("capacity (people)"))
    facilities = models.TextField(
        _("facilities"), blank=True, help_text=_("For example: drinking water, toilets, first aid.")
    )
    contact_phone = models.CharField(_("contact phone"), max_length=20, blank=True)
    is_active = models.BooleanField(_("active"), default=True)
    data_source = models.CharField(
        _("data source"), max_length=10, choices=DataSource, default=DataSource.OFFICIAL
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["name_en"]

    def __str__(self):
        label = self.name_en
        if self.data_source == DataSource.SIMULATED:
            label += " [SIMULATED]"
        return label

    def save(self, *args, **kwargs):
        # Always recalculate, so moving the centre on the map also updates its ward.
        self.ward = Ward.containing(self.location)
        super().save(*args, **kwargs)
