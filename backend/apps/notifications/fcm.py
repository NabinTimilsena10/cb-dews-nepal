"""Everything that talks to Firebase Cloud Messaging (FCM) is in this file.

Keeping it in one place means the tests can replace FCM with a fake, and the rest of
the code never needs to know how firebase-admin works.
"""
from datetime import timedelta
from pathlib import Path

import firebase_admin
from django.conf import settings
from django.utils import timezone
from firebase_admin import credentials, exceptions, messaging

from apps.alerts.models import Alert

from .models import Device

# FCM accepts at most 500 messages in one send_each() call.
MAX_BATCH = 500
# Push bodies are kept short (FCM payloads are limited to 4 KB, and Nepali letters take
# 3 bytes each). The app opens the full alert, with instructions, using alert_id.
MAX_BODY_CHARS = 300
APP_NAME = "cbdews"
# Must match the channel ids created in the mobile app (push_service.dart).
ANDROID_CHANNEL_ID = "disaster_alerts"
# Updates about the citizen's own reports: a normal notification, not a loud disaster alert.
REPORT_CHANNEL_ID = "report_updates"
# A report update is still worth getting a few days late (unlike an expired alert).
REPORT_TTL = timedelta(days=3)

# Firebase says this push ID will never work again: stop sending to the device.
# (INVALID_ARGUMENT can also mean a broken message, but our message format is fixed
# and covered by tests, so here it means a malformed push ID.)
DEAD_ID_ERRORS = (messaging.UnregisteredError, messaging.SenderIdMismatchError, exceptions.InvalidArgumentError)
# A short-term problem at Firebase or on the network: worth trying again later.
TEMPORARY_ERRORS = (
    exceptions.UnavailableError,
    exceptions.InternalError,
    exceptions.ResourceExhaustedError,  # includes QuotaExceededError
    exceptions.DeadlineExceededError,
)


class FirebaseNotConfigured(Exception):
    """The service account key is missing or unreadable. The message says what to fix."""


def get_app():
    """Return the Firebase connection, setting it up the first time it is needed."""
    try:
        return firebase_admin.get_app(APP_NAME)
    except ValueError:
        pass  # not set up yet in this process
    path = settings.FIREBASE_CREDENTIALS_FILE
    if not path:
        raise FirebaseNotConfigured("FIREBASE_CREDENTIALS_FILE is not set, so push notifications cannot be sent.")
    if not Path(path).is_file():
        raise FirebaseNotConfigured(
            f"Firebase credentials file not found at {path}, so push notifications cannot be sent."
        )
    try:
        key = credentials.Certificate(path)
    except (ValueError, OSError) as error:
        raise FirebaseNotConfigured(f"Firebase credentials file at {path} could not be read: {error}")
    return firebase_admin.initialize_app(key, name=APP_NAME)


def build_message(alert, device):
    """The push notification for one device, in that device's language."""
    nepali = device.language == "ne"
    title = alert.title_ne if nepali else alert.title_en
    body = alert.message_ne if nepali else alert.message_en
    if alert.source_type == Alert.SourceType.SIMULATED:
        title = f"[DEMO] {title}"  # nobody should mistake a demo for a real warning
    if len(body) > MAX_BODY_CHARS:
        body = body[: MAX_BODY_CHARS - 1] + "…"
    # Address the phone by its Firebase Installation ID (fid=...), or by the older
    # registration token (token=...) for devices that registered with one.
    target = "token" if device.push_id_type == Device.PushIdType.TOKEN else "fid"
    return messaging.Message(
        **{target: device.push_id},
        notification=messaging.Notification(title=title, body=body),
        # FCM data values must be strings.
        data={
            "alert_id": str(alert.pk),
            "severity": alert.severity,
            "hazard": alert.hazard,
            "source_type": alert.source_type,
        },
        android=messaging.AndroidConfig(
            priority="high",  # deliver now, even if the phone is in battery-saving mode
            # A phone that is offline until after the alert expires should not get it late.
            ttl=max(alert.expires_at - timezone.now(), timedelta(0)),
            # The high-importance channel the app creates (see the mobile app).
            notification=messaging.AndroidNotification(channel_id=ANDROID_CHANNEL_ID),
        ),
    )


# (English, Nepali) for the report statuses the reporter is told about.
REPORT_TITLES = {
    "VERIFIED": ("Your report was verified", "तपाईंको सूचना पुष्टि भयो"),
    "REJECTED": ("Your report was not accepted", "तपाईंको सूचना स्वीकार गरिएन"),
    "DUPLICATE": ("Your report was already reported", "तपाईंको सूचना पहिले नै आइसकेको थियो"),
}
REPORT_BODIES = {
    "VERIFIED": ("Thank you. The authority checked your report #{id} and confirmed it.",
                 "धन्यवाद। अधिकारीले तपाईंको सूचना #{id} जाँच गरी पुष्टि गर्नुभयो।"),
    "REJECTED": ("The authority checked your report #{id} and could not confirm it.",
                 "अधिकारीले तपाईंको सूचना #{id} जाँच गर्नुभयो तर पुष्टि गर्न सकेनन्।"),
    "DUPLICATE": ("Your report #{id} is about the same event as an earlier report. Thank you.",
                  "तपाईंको सूचना #{id} पहिले आएको सूचनासँगै मिल्छ। धन्यवाद।"),
}


def build_report_message(report, device):
    """The push telling a reporter their report was decided, in the device's language. The
    staff's reporter_message, if any, is the body; the description and photos are never sent."""
    nepali = device.language == "ne"
    title_en, title_ne = REPORT_TITLES[report.status]
    body_en, body_ne = REPORT_BODIES[report.status]
    title = title_ne if nepali else title_en
    body = report.reporter_message or (body_ne if nepali else body_en).format(id=report.pk)
    if report.is_simulated:
        title = f"[DEMO] {title}"
    if len(body) > MAX_BODY_CHARS:
        body = body[: MAX_BODY_CHARS - 1] + "…"
    target = "token" if device.push_id_type == Device.PushIdType.TOKEN else "fid"
    return messaging.Message(
        **{target: device.push_id},
        notification=messaging.Notification(title=title, body=body),
        data={"type": "report_status", "report_id": str(report.pk), "status": report.status},
        android=messaging.AndroidConfig(
            priority="normal",
            ttl=REPORT_TTL,
            notification=messaging.AndroidNotification(channel_id=REPORT_CHANNEL_ID),
        ),
    )


def send(messages, app):
    """Send up to MAX_BATCH messages. Returns one response per message, in the same order;
    each has .success, .message_id and .exception."""
    return messaging.send_each(messages, app=app).responses
