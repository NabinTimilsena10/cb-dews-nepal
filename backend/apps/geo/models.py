"""Places on the map: wards (areas) and evacuation centres (points).

All coordinates use SRID 4326 (WGS84 longitude/latitude, the same as GPS and GeoJSON).

Two kinds of ward:
- PILOT wards (is_pilot): real wards of the pilot, shown to everyone.
- TEST wards (is_test): made-up demo rectangles for automated tests, e2e_check and the
  simulate_* commands. They are left out of every public answer unless the request asks
  for them with ?include_test=true (the dashboard and the phone's test builds do).
"""
from django.contrib.gis.db import models
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class DataSource(models.TextChoices):
    """Where a record came from. SIMULATED records are demo data, never real.

    OPEN_DATA = published openly by others (e.g. OpenStreetMap), not by an authority.
    """

    OFFICIAL = "OFFICIAL", _("Official")
    OPEN_DATA = "OPEN_DATA", _("Open data")
    SIMULATED = "SIMULATED", _("Simulated (demo, not real)")


def wants_test_wards(request):
    """True if the request asks for test wards too: ?include_test=true (or 1)."""
    return request.query_params.get("include_test", "").lower() in ("1", "true")


class WardQuerySet(models.QuerySet):
    def public(self):
        """Every ward except the test wards."""
        return self.filter(is_test=False)

    def assessed(self):
        """The wards the risk engine looks at: pilot wards and test wards."""
        return self.filter(Q(is_pilot=True) | Q(is_test=True))


class Ward(models.Model):
    """One ward of a municipality, with its boundary on the map."""

    name_en = models.CharField(_("name (English)"), max_length=100)
    name_ne = models.CharField(_("name (Nepali)"), max_length=100)
    ward_number = models.PositiveSmallIntegerField(_("ward number"))
    municipality = models.CharField(_("municipality"), max_length=100)
    boundary = models.MultiPolygonField(_("boundary"), srid=4326)
    is_pilot = models.BooleanField(_("pilot ward"), default=False)
    is_test = models.BooleanField(
        _("test ward"), default=False,
        help_text=_("Made-up demo ward for tests. Hidden from the public website, the public API and the app."),
    )
    data_source = models.CharField(
        _("data source"), max_length=10, choices=DataSource, default=DataSource.OFFICIAL
    )
    # Where the boundary comes from, shown next to the ward (attribution).
    source_name = models.CharField(_("boundary source"), max_length=100, blank=True)
    source_url = models.URLField(_("boundary source link"), blank=True)
    licence = models.CharField(
        _("licence"), max_length=150, blank=True,
        help_text=_('With the required attribution, e.g. "ODbL 1.0 - © OpenStreetMap contributors".'),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    objects = WardQuerySet.as_manager()

    class Meta:
        ordering = ["municipality", "ward_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["municipality", "ward_number"], name="unique_ward_number_per_municipality"
            ),
            # A ward is either real (may be a pilot ward) or a test ward, never both.
            models.CheckConstraint(
                condition=~Q(is_pilot=True, is_test=True), name="ward_not_both_pilot_and_test"
            ),
        ]

    def __str__(self):
        label = f"{self.name_en} ({self.municipality}, ward {self.ward_number})"
        if self.is_test:
            label += " [TEST]"
        if self.data_source == DataSource.SIMULATED:
            label += " [SIMULATED - not a real boundary]"
        return label

    def clean(self):
        if self.is_pilot and self.is_test:
            raise ValidationError(_("A ward cannot be both a pilot ward and a test ward."))

    @classmethod
    def containing(cls, point, include_test=False):
        """The ward whose boundary contains the point, or None. Test wards only count with
        include_test=True, so a real place is never put in a made-up ward.

        If boundaries ever overlap, a real ward wins over a test ward, then the lowest id,
        so the answer is always the same.
        """
        wards = cls.objects.filter(boundary__contains=point)
        if not include_test:
            wards = wards.public()
        return wards.order_by("is_test", "id").first()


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
    # Who confirmed that this place is a real, usable centre, and when. Required for every
    # centre that is not SIMULATED: we never list a real-looking centre nobody has checked.
    source_name = models.CharField(
        _("verified by / source"), max_length=150, blank=True,
        help_text=_("For example: Pokhara Metropolitan City, Disaster Management Section."),
    )
    source_url = models.URLField(_("source link"), blank=True)
    verified_on = models.DateField(_("verified on"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["name_en"]

    def __str__(self):
        label = self.name_en
        if self.data_source == DataSource.SIMULATED:
            label += " [SIMULATED]"
        return label

    def clean(self):
        if self.data_source != DataSource.SIMULATED:
            missing = {}
            if not self.source_name.strip():
                missing["source_name"] = _("Say who verified this centre (or where the information comes from).")
            if self.verified_on is None:
                missing["verified_on"] = _("Give the date the centre was verified.")
            if missing:
                raise ValidationError(missing)

    def save(self, *args, **kwargs):
        # Always recalculate, so moving the centre on the map also updates its ward.
        # A SIMULATED centre may belong to a test ward; a real one never does.
        self.ward = Ward.containing(self.location, include_test=self.data_source == DataSource.SIMULATED)
        super().save(*args, **kwargs)
