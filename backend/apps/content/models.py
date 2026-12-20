"""Safety content shown to everyone, also offline on the phone: emergency phone numbers
and safety guidelines (what to do before, during and after a flood or landslide).

Both are edited in the Django admin. Every number and every guideline carries its source,
so the app can always say where it came from (we never present unchecked data as official).
"""
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.geo.models import Ward


class EmergencyContact(models.Model):
    """A phone number to call in an emergency, e.g. Nepal Police 100."""

    class Category(models.TextChoices):
        POLICE = "POLICE", _("Police")
        FIRE = "FIRE", _("Fire")
        AMBULANCE = "AMBULANCE", _("Ambulance")
        DISASTER = "DISASTER", _("Disaster")
        TRAFFIC = "TRAFFIC", _("Traffic")
        OTHER = "OTHER", _("Other")

    name_en = models.CharField(_("name (English)"), max_length=150)
    name_ne = models.CharField(_("name (Nepali)"), max_length=150)
    category = models.CharField(_("category"), max_length=10, choices=Category)
    phone = models.CharField(
        _("phone number"), max_length=20, help_text=_("Exactly as it is dialled, e.g. 100 or 061-123456.")
    )
    # Empty = a national number that works everywhere.
    ward = models.ForeignKey(
        Ward,
        verbose_name=_("ward"),
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="emergency_contacts",
        help_text=_("Leave empty for a number that applies everywhere."),
    )
    source_name = models.CharField(_("source"), max_length=200, help_text=_("Who publishes this number."))
    source_url = models.URLField(_("source link"), max_length=500)
    verified_on = models.DateField(_("verified on"), help_text=_("The day someone checked the number at the source."))
    is_active = models.BooleanField(_("active"), default=True)
    display_order = models.PositiveSmallIntegerField(_("display order"), default=100, help_text=_("Smaller first."))
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["display_order", "name_en"]

    def __str__(self):
        return f"{self.name_en} {self.phone}"


class SafetyGuideline(models.Model):
    """One piece of safety advice, e.g. "Before a flood: prepare an emergency bag"."""

    class Hazard(models.TextChoices):
        FLOOD = "FLOOD", _("Flood")
        LANDSLIDE = "LANDSLIDE", _("Landslide")
        HEAVY_RAIN = "HEAVY_RAIN", _("Heavy rain")
        GENERAL = "GENERAL", _("General")

    class Phase(models.TextChoices):
        BEFORE = "BEFORE", _("Before")
        DURING = "DURING", _("During")
        AFTER = "AFTER", _("After")

    hazard = models.CharField(_("hazard"), max_length=10, choices=Hazard)
    phase = models.CharField(_("phase"), max_length=6, choices=Phase)
    title_en = models.CharField(_("title (English)"), max_length=200)
    title_ne = models.CharField(_("title (Nepali)"), max_length=200)
    body_en = models.TextField(_("text (English)"))
    body_ne = models.TextField(_("text (Nepali)"))
    source_name = models.CharField(_("source"), max_length=200)
    source_url = models.URLField(_("source link"), max_length=500, blank=True)
    # True = written for the prototype and not yet checked against official material.
    # The web and the app show a note on such guidance.
    is_prototype = models.BooleanField(
        _("prototype content (not yet reviewed)"),
        default=True,
        help_text=_(
            "Tick off only after the text has been reviewed against official NDRRMA / "
            "Nepal Red Cross material, and update the source."
        ),
    )
    order = models.PositiveSmallIntegerField(_("order"), default=100, help_text=_("Smaller first."))
    # Goes up by one each time the title or text changes (see save()).
    version = models.PositiveIntegerField(_("version"), default=1, editable=False)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    TEXT_FIELDS = ["title_en", "title_ne", "body_en", "body_ne"]

    class Meta:
        ordering = ["hazard", "phase", "order", "id"]

    def __str__(self):
        return f"{self.get_hazard_display()} / {self.get_phase_display()}: {self.title_en}"

    def save(self, *args, **kwargs):
        if self.pk:
            old = SafetyGuideline.objects.filter(pk=self.pk).values(*self.TEXT_FIELDS).first()
            if old and any(old[f] != getattr(self, f) for f in self.TEXT_FIELDS):
                self.version += 1
        super().save(*args, **kwargs)
