"""Sending a published alert by push (services.deliver_push and the Celery task).
Firebase is replaced by FakeFCM (see conftest.py)."""
from unittest import mock

import pytest
from firebase_admin import exceptions, messaging

from apps.alerts import services as alert_services
from apps.alerts.tests.conftest import alert_data
from apps.notifications import services
from apps.notifications.models import AlertDelivery
from apps.notifications.tasks import send_alert_push

from .conftest import make_device

pytestmark = pytest.mark.django_db


def test_only_active_devices_in_the_alerts_wards_get_it(fake_fcm, publish, ward_a, ward_b):
    make_device("tok-a-english-000000001", [ward_a])
    make_device("tok-a-and-b-0000000002", [ward_a, ward_b])  # in both: still only one message
    make_device("tok-b-only-00000000003", [ward_b])
    make_device("tok-a-switched-off-004", [ward_a], is_active=False)
    alert = publish()

    assert services.deliver_push(alert.pk) == 0
    assert sorted(fake_fcm.targets()) == ["tok-a-and-b-0000000002", "tok-a-english-000000001"]


def test_a_delivery_record_is_written_for_each_device(fake_fcm, publish, ward_a):
    device = make_device("tok-a-english-000000001", [ward_a])
    alert = publish()
    services.deliver_push(alert.pk)

    delivery = AlertDelivery.objects.get()
    assert (delivery.alert, delivery.device, delivery.channel, delivery.status) == (alert, device, "PUSH", "SENT")
    assert delivery.provider_ref == "msg-1" and delivery.attempts == 1 and delivery.sent_at is not None


@pytest.mark.parametrize(
    "source_type, language, expected_title",
    [
        ("SIMULATED", "en", "[DEMO] Test flood alert"),
        ("SIMULATED", "ne", "[DEMO] परीक्षण बाढी चेतावनी"),
        ("ADMIN", "ne", "परीक्षण बाढी चेतावनी"),
    ],
)
def test_message_is_in_the_device_language_and_demo_is_labelled(
    fake_fcm, publish, ward_a, source_type, language, expected_title
):
    make_device("tok-a-000000000000001", [ward_a], language=language)
    alert = publish(source_type=source_type)
    services.deliver_push(alert.pk)

    [message] = fake_fcm.sent
    assert message.notification.title == expected_title
    assert message.notification.body == (alert.message_ne if language == "ne" else alert.message_en)
    assert message.data == {
        "alert_id": str(alert.pk), "severity": "HIGH", "hazard": "FLOOD", "source_type": source_type,
    }
    assert message.android.priority == "high"
    assert message.android.notification.channel_id == "disaster_alerts"


@pytest.mark.parametrize("push_id_type, field", [("FID", "fid"), ("TOKEN", "token")])
def test_message_is_addressed_by_the_devices_id_type(fake_fcm, publish, ward_a, push_id_type, field):
    make_device("id-a-000000000000000001", [ward_a], push_id_type=push_id_type)
    services.deliver_push(publish().pk)

    [message] = fake_fcm.sent
    assert getattr(message, field) == "id-a-000000000000000001"
    other = "token" if field == "fid" else "fid"
    assert getattr(message, other) is None


def test_long_messages_are_shortened(fake_fcm, publish, ward_a):
    make_device("tok-a-000000000000001", [ward_a])
    alert = publish(message_en="x" * 1000)
    services.deliver_push(alert.pk)
    assert len(fake_fcm.sent[0].notification.body) == 300


@pytest.mark.parametrize(
    "error",
    [
        messaging.UnregisteredError("Requested entity was not found."),
        exceptions.InvalidArgumentError("The registration token is not a valid FCM registration token"),
    ],
)
def test_invalid_push_ids_are_switched_off(fake_fcm, publish, ward_a, error):
    good = make_device("tok-good-0000000000001", [ward_a])
    bad = make_device("tok-bad-00000000000002", [ward_a])
    fake_fcm.errors[bad.push_id] = error
    alert = publish()
    services.deliver_push(alert.pk)

    good.refresh_from_db()
    bad.refresh_from_db()
    assert good.is_active and not bad.is_active
    failed = AlertDelivery.objects.get(device=bad)
    assert failed.status == "FAILED" and "Invalid or unregistered push ID" in failed.error


def test_running_twice_sends_only_once(fake_fcm, publish, ward_a):
    make_device("tok-a-000000000000001", [ward_a])
    make_device("tok-a-000000000000002", [ward_a])
    alert = publish()

    services.deliver_push(alert.pk)
    services.deliver_push(alert.pk)
    send_alert_push.apply(args=[alert.pk])  # the real task, run in this process

    assert len(fake_fcm.sent) == 2
    assert AlertDelivery.objects.count() == 2
    assert set(AlertDelivery.objects.values_list("status", flat=True)) == {"SENT"}


def test_missing_credentials_marks_deliveries_failed(publish, ward_a, settings, caplog):
    settings.FIREBASE_CREDENTIALS_FILE = "/app/secrets/does-not-exist.json"
    make_device("tok-a-000000000000001", [ward_a])
    alert = publish()

    with mock.patch("apps.notifications.fcm.send") as send:
        assert services.deliver_push(alert.pk) == 0
    send.assert_not_called()

    delivery = AlertDelivery.objects.get()
    assert delivery.status == "FAILED"
    assert "credentials file not found at /app/secrets/does-not-exist.json" in delivery.error
    assert "not sent" in caplog.text


def test_temporary_error_is_retried_until_it_works(fake_fcm, publish, ward_a):
    device = make_device("tok-a-000000000000001", [ward_a])
    fake_fcm.errors[device.push_id] = [exceptions.UnavailableError("FCM busy"), None]
    alert = publish()

    send_alert_push.apply(args=[alert.pk])  # eager: retries run at once, without waiting

    delivery = AlertDelivery.objects.get()
    assert delivery.status == "SENT" and delivery.attempts == 2


def test_temporary_error_that_never_clears_ends_as_failed(fake_fcm, publish, ward_a):
    device = make_device("tok-a-000000000000001", [ward_a])
    fake_fcm.errors[device.push_id] = [exceptions.UnavailableError("FCM busy")] * 10
    alert = publish()

    send_alert_push.apply(args=[alert.pk])

    delivery = AlertDelivery.objects.get()
    assert delivery.status == "FAILED"
    assert delivery.attempts == send_alert_push.max_retries + 1
    assert "Gave up after 6 attempts" in delivery.error
    device.refresh_from_db()
    assert device.is_active  # a temporary problem does not switch the device off


def test_cancelled_alert_is_not_sent(fake_fcm, publish, ward_a):
    make_device("tok-a-000000000000001", [ward_a])
    alert = publish()
    alert_services.cancel_alert(alert, None, "False alarm")

    services.deliver_push(alert.pk)
    assert fake_fcm.sent == []


def test_publishing_queues_the_task_after_commit(publish, django_capture_on_commit_callbacks):
    with mock.patch("apps.alerts.services.send_alert_push") as task, mock.patch("apps.alerts.services.send_alert_sms"):
        with django_capture_on_commit_callbacks(execute=True):
            alert = publish()
    task.delay.assert_called_once_with(alert.pk)


def test_approving_does_not_queue_the_task(ward_a, django_capture_on_commit_callbacks):
    with mock.patch("apps.alerts.services.send_alert_push") as task, mock.patch("apps.alerts.services.send_alert_sms") as sms_task:
        with django_capture_on_commit_callbacks(execute=True):
            alert = alert_services.create_alert(None, alert_data(ward_a))
            alert_services.approve_alert(alert, None)
    task.delay.assert_not_called()
    sms_task.delay.assert_not_called()
