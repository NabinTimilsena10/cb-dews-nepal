"""Helpers for push tests. Firebase is never contacted: FakeFCM stands in for it.
All push IDs, devices and alerts here are SIMULATED test data."""
from types import SimpleNamespace

import pytest

from apps.alerts import services as alert_services
from apps.alerts.tests.conftest import alert_data
from apps.notifications.models import Device


class FakeFCM:
    """Records every message "sent" and answers like FCM would.

    errors maps a push ID to the exception FCM should report for it, e.g.
    fake.errors["id-bad"] = messaging.UnregisteredError("gone"). A list of exceptions is
    used one per call (None = success), to imitate an error that goes away.
    """

    def __init__(self):
        self.sent = []  # every Message passed to send(), in order
        self.calls = 0
        self.errors = {}

    def send(self, messages, app):
        self.calls += 1
        responses = []
        for message in messages:
            self.sent.append(message)
            error = self.errors.get(target(message))
            if isinstance(error, list):
                error = error.pop(0) if error else None
            if error is None:
                responses.append(SimpleNamespace(success=True, message_id=f"msg-{len(self.sent)}", exception=None))
            else:
                responses.append(SimpleNamespace(success=False, message_id=None, exception=error))
        return responses

    def targets(self):
        return [target(message) for message in self.sent]


def target(message):
    """The push ID a message is addressed to, whether by fid or by (old) token."""
    return message.fid or message.token


@pytest.fixture
def fake_fcm(monkeypatch):
    fake = FakeFCM()
    monkeypatch.setattr("apps.notifications.fcm.get_app", lambda: object())
    monkeypatch.setattr("apps.notifications.fcm.send", fake.send)
    return fake


def make_device(push_id, wards, language="en", is_active=True, push_id_type="FID"):
    device = Device.objects.create(
        push_id=push_id, push_id_type=push_id_type, platform="ANDROID", language=language, is_active=is_active
    )
    device.wards.set(wards)
    return device


@pytest.fixture
def publish(db, ward_a):
    """publish(**changes) creates, approves and publishes an alert (in ward_a by default)."""

    def _publish(**changes):
        alert = alert_services.create_alert(None, alert_data(ward_a, **changes))
        alert = alert_services.approve_alert(alert, None)
        return alert_services.publish_alert(alert, None)

    return _publish
