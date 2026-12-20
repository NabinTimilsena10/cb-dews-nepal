"""The rules for devices, SMS recipients and deliveries (push and SMS). Views and tasks call
these functions."""
import logging

from django.db import transaction
from django.utils import timezone

from apps.alerts.models import Alert

from . import fcm, sms
from .models import AlertDelivery, Device, ReportNotification, SmsRecipient

logger = logging.getLogger(__name__)

Status = AlertDelivery.Status
PUSH = AlertDelivery.Channel.PUSH
SMS = AlertDelivery.Channel.SMS


# --- Devices ---


@transaction.atomic
def register_device(push_id, push_id_type, platform, language, wards, user=None):
    """Create or update the device with this push ID. Returns (device, created).

    Registering again (e.g. every time the app starts) updates the language and wards
    and switches the device back on. user is None for people without an account; an
    anonymous re-register keeps any earlier link to an account.
    """
    values = {
        "push_id_type": push_id_type, "platform": platform, "language": language,
        "is_active": True, "last_seen": timezone.now(),
    }
    if user is not None:
        values["user"] = user
    device, created = Device.objects.update_or_create(push_id=push_id, defaults=values)
    device.wards.set(wards)
    return device, created


def unlink_device(push_id, user):
    """The user logged out on this phone: it keeps its alerts but no longer belongs to their
    account, so it stops getting their report updates. Only the user's own device is changed."""
    Device.objects.filter(push_id=push_id, user=user).update(user=None)


def unregister_device(push_id):
    """Stop sending to this device and unlink it from any account. The row is kept so the
    delivery history stays complete. Unknown IDs are ignored."""
    Device.objects.filter(push_id=push_id).update(is_active=False, user=None)


# --- Sending an alert ---


def deliver_push(alert_id, last_try=False):
    """Send one alert by push to every active device subscribed to any of its wards.

    Safe to run more than once: a device gets one AlertDelivery row per alert, and only
    QUEUED rows are sent, so SENT and FAILED rows are never sent again.

    Returns how many deliveries hit a temporary error and are still QUEUED, so the task
    can try again later. When last_try is True those are marked FAILED instead.
    """
    alert = Alert.objects.get(pk=alert_id)
    queued = AlertDelivery.objects.filter(alert=alert, channel=PUSH, status=Status.QUEUED)

    if not alert.is_active:
        queued.update(status=Status.FAILED, error="Alert is no longer active (cancelled or expired); not sent.")
        return 0

    # One QUEUED row per subscribed device. ignore_conflicts skips devices that already
    # have a row from an earlier run (the unique constraint), so nothing is duplicated.
    devices = Device.objects.filter(is_active=True, wards__in=alert.wards.all()).distinct()
    AlertDelivery.objects.bulk_create(
        [AlertDelivery(alert=alert, device=device, channel=PUSH) for device in devices], ignore_conflicts=True
    )
    queued.filter(device__is_active=False).update(
        status=Status.FAILED, error="Device was unregistered before the alert was sent."
    )

    pending = list(queued.select_related("device"))
    if not pending:
        return 0

    try:
        app = fcm.get_app()
    except fcm.FirebaseNotConfigured as error:
        # Do not crash and do not pretend: record exactly why nothing was sent.
        logger.warning("Push for alert %s not sent: %s", alert.pk, error)
        queued.update(status=Status.FAILED, error=str(error))
        return 0

    for start in range(0, len(pending), fcm.MAX_BATCH):
        batch = pending[start : start + fcm.MAX_BATCH]
        messages = [fcm.build_message(alert, delivery.device) for delivery in batch]
        _send_batch(AlertDelivery, batch, messages, app, last_try, f"alert {alert.pk}")

    return queued.count()


# --- Sending an alert by SMS ---


def sms_recipients_for(alert):
    """Active SMS recipients in any of the alert's wards. The safety rule: a SIMULATED alert
    goes ONLY to test recipients (is_test=True), whatever the provider."""
    recipients = SmsRecipient.objects.filter(is_active=True, wards__in=alert.wards.all()).distinct()
    if alert.source_type == Alert.SourceType.SIMULATED:
        recipients = recipients.filter(is_test=True)
    return recipients


def deliver_sms(alert_id, last_try=False):
    """Send one alert by SMS to every recipient sms_recipients_for() returns.

    Works like deliver_push: one AlertDelivery row (channel SMS) per recipient, only QUEUED
    rows are sent, so a retry never sends an SMS twice. Each row is saved straight after its
    SMS, so even a crash half-way does not resend the ones already sent.
    Returns how many rows hit a temporary error and are still QUEUED (the task retries them);
    when last_try is True those are marked FAILED instead.
    """
    alert = Alert.objects.get(pk=alert_id)
    queued = AlertDelivery.objects.filter(alert=alert, channel=SMS, status=Status.QUEUED)

    if not alert.is_active:
        queued.update(status=Status.FAILED, error="Alert is no longer active (cancelled or expired); not sent.")
        return 0

    AlertDelivery.objects.bulk_create(
        [AlertDelivery(alert=alert, sms_recipient=r, channel=SMS) for r in sms_recipients_for(alert)],
        ignore_conflicts=True,
    )
    # Checked again at sending time: a recipient may have changed since the row was made.
    queued.filter(sms_recipient__is_active=False).update(
        status=Status.FAILED, error="SMS recipient was switched off before the alert was sent."
    )
    if alert.source_type == Alert.SourceType.SIMULATED:
        queued.filter(sms_recipient__is_test=False).update(
            status=Status.FAILED, error="SIMULATED alerts are sent only to TEST recipients; not sent."
        )

    pending = list(queued.select_related("sms_recipient"))
    if not pending:
        return 0

    try:
        provider = sms.get_provider()
    except sms.SmsNotConfigured as error:
        logger.warning("SMS for alert %s not sent: %s", alert.pk, error)
        queued.update(status=Status.FAILED, error=str(error))
        return 0

    wards = list(alert.wards.all())
    for delivery in pending:
        recipient = delivery.sms_recipient
        text = sms.build_alert_sms(alert, recipient.language, wards)
        try:
            result = provider.send(recipient.phone, text)
        except Exception as error:  # a bug or surprise in the provider: never lose the others
            logger.exception("SMS provider %s crashed for alert %s", provider.name, alert.pk)
            result = sms.SendResult(ok=False, temporary=True, error=f"{type(error).__name__}: {error}")
        _record_sms(delivery, text, result, last_try)

    return queued.count()


def _record_sms(delivery, text, result, last_try):
    now = timezone.now()
    delivery.attempts += 1
    delivery.message = text
    delivery.sms_parts = sms.sms_size(text).parts
    if result.ok:
        delivery.status, delivery.provider_ref, delivery.sent_at, delivery.error = Status.SENT, result.provider_ref, now, ""
    elif result.temporary and not last_try:
        delivery.error = f"Temporary error, will retry: {result.error}"  # stays QUEUED
    elif result.temporary:
        delivery.status, delivery.error = Status.FAILED, f"Gave up after {delivery.attempts} attempts: {result.error}"
    else:
        delivery.status, delivery.error = Status.FAILED, result.error
    delivery.save(update_fields=["status", "provider_ref", "sent_at", "error", "attempts", "message", "sms_parts", "updated_at"])


# --- Telling a reporter their report was decided ---


def deliver_report_push(report_id, last_try=False):
    """Push "your report was verified / not accepted / a duplicate" to the reporter's own
    active devices (those registered while logged in to their account).

    Works like deliver_push: one ReportNotification row per device and status, only QUEUED
    rows are sent, and the return value is how many still wait for a retry.
    """
    from apps.reports.models import HazardReport  # here, not at the top: reports imports this app

    report = HazardReport.objects.get(pk=report_id)
    if report.status not in fcm.REPORT_TITLES:
        return 0  # nothing to announce (e.g. still under review)
    devices = Device.objects.filter(user_id=report.reporter_id, is_active=True)
    ReportNotification.objects.bulk_create(
        [ReportNotification(report=report, device=d, report_status=report.status) for d in devices],
        ignore_conflicts=True,
    )
    queued = ReportNotification.objects.filter(report=report, report_status=report.status, status=Status.QUEUED)
    queued.filter(device__is_active=False).update(status=Status.FAILED, error="Device was unregistered before sending.")
    queued.exclude(device__user_id=report.reporter_id).update(
        status=Status.FAILED, error="Device was logged out of the reporter's account before sending."
    )

    pending = list(queued.select_related("device"))
    if not pending:
        return 0
    try:
        app = fcm.get_app()
    except fcm.FirebaseNotConfigured as error:
        logger.warning("Report update for report %s not sent: %s", report.pk, error)
        queued.update(status=Status.FAILED, error=str(error))
        return 0

    for start in range(0, len(pending), fcm.MAX_BATCH):
        batch = pending[start : start + fcm.MAX_BATCH]
        messages = [fcm.build_report_message(report, row.device) for row in batch]
        _send_batch(ReportNotification, batch, messages, app, last_try, f"report {report.pk}")
    return queued.count()


def _send_batch(model, batch, messages, app, last_try, label):
    """Send one batch and record the result on each row (AlertDelivery or ReportNotification)."""
    try:
        responses = fcm.send(messages, app)
    except Exception as error:  # the whole call failed, e.g. no network: treat as temporary
        logger.exception("Push batch for %s failed", label)
        responses = [None] * len(batch)
        batch_error = error
    else:
        batch_error = None

    now = timezone.now()
    dead_devices = []
    for delivery, response in zip(batch, responses):
        delivery.attempts += 1
        delivery.updated_at = now  # bulk_update() does not fill auto_now fields itself
        error = batch_error if response is None else response.exception
        if response is not None and response.success:
            delivery.status, delivery.provider_ref, delivery.sent_at, delivery.error = Status.SENT, response.message_id, now, ""
        elif isinstance(error, fcm.DEAD_ID_ERRORS):
            delivery.status, delivery.error = Status.FAILED, f"Invalid or unregistered push ID: {error}"
            dead_devices.append(delivery.device_id)
        elif isinstance(error, fcm.TEMPORARY_ERRORS) or response is None:
            if last_try:
                delivery.status = Status.FAILED
                delivery.error = f"Gave up after {delivery.attempts} attempts: {error}"
            else:
                delivery.error = f"Temporary error, will retry: {error}"  # stays QUEUED
        else:
            delivery.status, delivery.error = Status.FAILED, f"{type(error).__name__}: {error}"

    model.objects.bulk_update(batch, ["status", "provider_ref", "sent_at", "error", "attempts", "updated_at"])
    if dead_devices:
        Device.objects.filter(pk__in=dead_devices).update(is_active=False)
