"""Phones that receive push alerts, people who receive alerts by SMS, and a record of every
alert sent to each of them. Also a record of every "your report was decided" push sent to a
reporter's phones.

Privacy (decision D8): a device stores only the wards it chose, never its GPS location.
An SMS recipient is added by staff, only with the person's consent (consent_given_on).
"""
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.accounts.fields import PhoneField

from apps.accounts.models import User
from apps.alerts.models import Alert
from apps.geo.models import Ward


class Device(models.Model):
    """One app installation. No account needed: anyone can get alerts for their wards."""

    class Platform(models.TextChoices):
        ANDROID = "ANDROID", _("Android")
        IOS = "IOS", _("iOS")
        WEB = "WEB", _("Web")

    class PushIdType(models.TextChoices):
        """How Firebase addresses this installation. FID is current; TOKEN (the older
        registration token) is deprecated by Firebase and kept only as a fallback."""

        FID = "FID", _("Firebase Installation ID")
        TOKEN = "TOKEN", _("Registration token (deprecated)")

    # The address Firebase gives each app installation. Unique: one row per installation.
    push_id = models.CharField(_("push ID"), max_length=512, unique=True)
    push_id_type = models.CharField(_("push ID type"), max_length=5, choices=PushIdType, default=PushIdType.FID)
    platform = models.CharField(_("platform"), max_length=10, choices=Platform)
    # Empty when the person has no account or is not logged in.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("user"), on_delete=models.SET_NULL,
        null=True, blank=True, related_name="devices",
    )
    language = models.CharField(
        _("language"), max_length=2, choices=User.Language, default=User.Language.NEPALI
    )
    wards = models.ManyToManyField(Ward, verbose_name=_("subscribed wards"), related_name="devices")
    # False after the app unregisters or Firebase says the push ID is no longer valid.
    is_active = models.BooleanField(_("active"), default=True)
    last_seen = models.DateTimeField(_("last seen"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["-last_seen", "-id"]

    def __str__(self):
        # Only the end of the push ID: enough to tell devices apart in the admin.
        return f"{self.get_platform_display()} …{self.push_id[-8:]}"


# Nepali mobile networks: 96x, 97x and 98x (NTC, Ncell, Smart). PhoneField already checks
# "10 digits starting with 9"; this also refuses landline-like and unused prefixes.
validate_mobile_prefix = RegexValidator(
    regex=r"^9[678]", message=_("Enter a Nepali mobile number starting with 96, 97 or 98.")
)


class SmsRecipient(models.Model):
    """A person who gets alerts for their wards by SMS, e.g. a ward coordinator or community
    leader, who may not have a smartphone. Added and managed by AUTHORITY / ADMIN staff only.

    is_test: a test phone (or a made-up number). SIMULATED alerts are sent ONLY to test
    recipients, whatever the provider, so a demo never reaches a real person by SMS.
    Recipients are switched off (is_active=False), not deleted, so the delivery history stays.
    """

    name = models.CharField(_("name"), max_length=150)
    phone = PhoneField(
        _("mobile number"), max_length=20, unique=True, validators=[validate_mobile_prefix],
        error_messages={"unique": _("An SMS recipient with this number already exists.")},
    )
    language = models.CharField(
        _("language"), max_length=2, choices=User.Language, default=User.Language.NEPALI
    )
    wards = models.ManyToManyField(Ward, verbose_name=_("wards"), related_name="sms_recipients")
    role_note = models.CharField(
        _("role"), max_length=150, blank=True, help_text=_('For example "ward coordinator" or "community leader".')
    )
    consent_given_on = models.DateField(
        _("consent given on"), help_text=_("The date the person agreed to receive alert SMS.")
    )
    is_test = models.BooleanField(
        _("test recipient"), default=False,
        help_text=_("Gets SIMULATED (demo) alerts. Only test recipients ever get SIMULATED alerts."),
    )
    is_active = models.BooleanField(_("active"), default=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("added by"), on_delete=models.SET_NULL,
        null=True, blank=True, related_name="sms_recipients_added",
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["-is_active", "name", "id"]

    def __str__(self):
        label = f"{self.name} (…{self.phone[-4:]})"
        return f"{label} [TEST]" if self.is_test else label


class AlertDelivery(models.Model):
    """One attempt to get one alert to one device (PUSH) or one SMS recipient (SMS).

    A row points to exactly one of the two: a device for PUSH, an SMS recipient for SMS. The
    database checks this (delivery_target_matches_channel), so no code path can mix them up.
    Unique on (alert, device, channel) and on (alert, sms_recipient): however often the task
    is retried, each one gets at most one row per alert, and a SENT row is never sent again.
    """

    class Channel(models.TextChoices):
        PUSH = "PUSH", _("Push notification")
        SMS = "SMS", _("SMS")

    class Status(models.TextChoices):
        QUEUED = "QUEUED", _("Queued")  # waiting to be sent, or waiting for a retry
        SENT = "SENT", _("Sent")  # accepted by the provider (FCM); not proof it was read
        FAILED = "FAILED", _("Failed")  # gave up; see error

    alert = models.ForeignKey(Alert, verbose_name=_("alert"), on_delete=models.PROTECT, related_name="deliveries")
    device = models.ForeignKey(
        Device, verbose_name=_("device"), on_delete=models.CASCADE, related_name="deliveries", null=True, blank=True
    )
    # PROTECT: a recipient with deliveries cannot be deleted, only switched off.
    sms_recipient = models.ForeignKey(
        SmsRecipient, verbose_name=_("SMS recipient"), on_delete=models.PROTECT, related_name="deliveries",
        null=True, blank=True,
    )
    channel = models.CharField(_("channel"), max_length=5, choices=Channel)
    status = models.CharField(_("status"), max_length=6, choices=Status, default=Status.QUEUED)
    provider_ref = models.CharField(
        _("provider reference"), max_length=255, blank=True, help_text=_("The message id from FCM or the SMS provider.")
    )
    # SMS only: the exact text sent and how many SMS parts it took (what the provider charges).
    message = models.TextField(_("message sent"), blank=True)
    sms_parts = models.PositiveSmallIntegerField(_("SMS parts"), null=True, blank=True)
    error = models.TextField(_("error"), blank=True)
    attempts = models.PositiveSmallIntegerField(_("attempts"), default=0)
    sent_at = models.DateTimeField(_("sent at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name_plural = _("alert deliveries")
        constraints = [
            models.UniqueConstraint(fields=["alert", "device", "channel"], name="one_delivery_per_alert_device_channel"),
            models.UniqueConstraint(fields=["alert", "sms_recipient"], name="one_delivery_per_alert_sms_recipient"),
            models.CheckConstraint(
                condition=(
                    Q(channel="PUSH", device__isnull=False, sms_recipient__isnull=True)
                    | Q(channel="SMS", device__isnull=True, sms_recipient__isnull=False)
                ),
                name="delivery_target_matches_channel",
                violation_error_message=_("A PUSH delivery needs a device; an SMS delivery needs an SMS recipient."),
            ),
        ]

    def __str__(self):
        target = self.device if self.channel == self.Channel.PUSH else self.sms_recipient
        return f"Alert #{self.alert_id} → {target} ({self.channel}, {self.status})"


class ReportNotification(models.Model):
    """One push to one of a reporter's phones, telling them their hazard report was decided
    (VERIFIED, REJECTED or DUPLICATE). The same idea as AlertDelivery, for report updates.

    Unique on (report, device, report_status, channel): retries never send the same news twice.
    """

    report = models.ForeignKey(
        "reports.HazardReport", verbose_name=_("report"), on_delete=models.CASCADE, related_name="notifications"
    )
    device = models.ForeignKey(
        Device, verbose_name=_("device"), on_delete=models.CASCADE, related_name="report_notifications"
    )
    report_status = models.CharField(_("report status announced"), max_length=20)
    channel = models.CharField(
        _("channel"), max_length=5, choices=AlertDelivery.Channel, default=AlertDelivery.Channel.PUSH
    )
    status = models.CharField(
        _("status"), max_length=6, choices=AlertDelivery.Status, default=AlertDelivery.Status.QUEUED
    )
    provider_ref = models.CharField(_("provider reference"), max_length=255, blank=True)
    error = models.TextField(_("error"), blank=True)
    attempts = models.PositiveSmallIntegerField(_("attempts"), default=0)
    sent_at = models.DateTimeField(_("sent at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["report", "device", "report_status", "channel"], name="one_notification_per_report_status_device"
            )
        ]

    def __str__(self):
        return f"Report #{self.report_id} {self.report_status} → {self.device} ({self.status})"
