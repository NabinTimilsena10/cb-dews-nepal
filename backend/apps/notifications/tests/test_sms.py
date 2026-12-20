"""SMS: part counting, the alert text, the safety rule for SIMULATED alerts, who gets an SMS,
idempotency, the console and Sparrow providers, failures, and the Celery task.

No real SMS is ever sent: the provider is the console provider or FakeSms below, and the
Sparrow tests replace the network call. All recipients and numbers are SIMULATED test data.
"""
import io
import json
import logging
import urllib.error
from datetime import date
from unittest import mock

import pytest
from django.db import IntegrityError, transaction

from apps.alerts import services as alert_services
from apps.notifications import services, sms
from apps.notifications.models import AlertDelivery, SmsRecipient
from apps.notifications.tasks import send_alert_sms

from .conftest import make_device

pytestmark = pytest.mark.django_db


class FakeSms:
    """Records every SMS "sent". results maps a number to a SendResult (or a list, one per call)."""

    name = "fake"

    def __init__(self):
        self.sent = []  # (phone, text)
        self.results = {}

    def send(self, phone, text):
        self.sent.append((phone, text))
        result = self.results.get(phone)
        if isinstance(result, list):
            result = result.pop(0) if result else None
        return result or sms.SendResult(ok=True, provider_ref=f"fake:{len(self.sent)}")

    def phones(self):
        return sorted(phone for phone, _text in self.sent)


@pytest.fixture
def fake_sms(monkeypatch):
    fake = FakeSms()
    monkeypatch.setattr("apps.notifications.sms.get_provider", lambda: fake)
    return fake


def make_recipient(phone, wards, language="en", is_test=True, is_active=True, name="Test person"):
    recipient = SmsRecipient.objects.create(
        name=name, phone=phone, language=language, is_test=is_test, is_active=is_active,
        consent_given_on=date(2026, 12, 1),
    )
    recipient.wards.set(wards)
    return recipient


# --- Part counting ---


@pytest.mark.parametrize(
    "text, encoding, parts",
    [
        ("", "GSM-7", 0),
        ("a" * 160, "GSM-7", 1),  # GSM-7: 160 in one SMS
        ("a" * 161, "GSM-7", 2),  # ...then parts of 153
        ("a" * 306, "GSM-7", 2),
        ("a" * 307, "GSM-7", 3),
        ("{" * 80, "GSM-7", 1),  # extension characters take 2 places: 160
        ("{" * 81, "GSM-7", 2),
        ("a" + "{" * 76, "GSM-7", 1),  # 153 places, still one SMS
        ("क" * 70, "UCS-2", 1),  # Unicode (Nepali): 70 in one SMS
        ("क" * 71, "UCS-2", 2),  # ...then parts of 67
        ("क" * 134, "UCS-2", 2),
        ("क" * 135, "UCS-2", 3),
        ("a" * 69 + "क", "UCS-2", 1),  # one Nepali letter makes the whole SMS Unicode
        ("a" * 70 + "क", "UCS-2", 2),
        ("😀" * 35, "UCS-2", 1),  # an emoji takes 2 places
        ("😀" * 34 + "a" * 3, "UCS-2", 2),  # 71 places
    ],
)
def test_sms_parts_are_counted_correctly(text, encoding, parts):
    size = sms.sms_size(text)
    assert (size.encoding, size.parts) == (encoding, parts)


def test_a_two_place_character_is_not_split_between_parts():
    # 306 places = exactly 2 x 153, but the "{" (2 places) does not fit after the first 152
    # letters, so it starts part 2, which then holds 2 + 152 = 154 > 153: 3 parts.
    assert sms.sms_size("a" * 152 + "{" + "a" * 152).units == 306
    assert sms.sms_size("a" * 152 + "{" + "a" * 152).parts == 3


def test_gsm_text_with_a_euro_sign_is_still_gsm():
    assert sms.sms_size("Price 5€").encoding == "GSM-7"
    assert sms.sms_size("Price 5€").units == 9


# --- The alert text ---


def test_english_sms_text(publish, ward_a):
    alert = publish(source_type="ADMIN", severity="HIGH", hazard="FLOOD")
    text = sms.build_alert_sms(alert, "en")
    assert text == "[CB-DEWS] HIGH flood risk: Test Ward 1. Move to higher ground. Follow DHM/local authorities."
    # "[" and "]" are GSM-7 extension characters: 2 places each, so 2 more than the length.
    assert sms.sms_size(text) == sms.SmsSize("GSM-7", len(text) + 2, 1)


def test_nepali_sms_text(publish, ward_a):
    alert = publish(source_type="ADMIN", severity="CRITICAL", hazard="LANDSLIDE")
    text = sms.build_alert_sms(alert, "ne")
    assert text == (
        "[CB-DEWS] परीक्षण वडा 1: पहिरोको अति गम्भीर जोखिम। भिरालो ठाउँबाट टाढा जानुहोस्। "
        "DHM/स्थानीय निकायको निर्देशन मान्नुहोस्।"
    )
    assert sms.sms_size(text).encoding == "UCS-2" and sms.sms_size(text).parts == 2


@pytest.mark.parametrize("language, prefix", [("en", "DEMO, NOT REAL: [CB-DEWS]"), ("ne", "DEMO: [CB-DEWS]")])
def test_simulated_sms_starts_with_demo(publish, ward_a, language, prefix):
    alert = publish(source_type="SIMULATED")
    assert sms.build_alert_sms(alert, language).startswith(prefix)


@pytest.mark.parametrize("hazard", ["FLOOD", "LANDSLIDE", "HEAVY_RAIN", "OTHER"])
@pytest.mark.parametrize("severity", ["LOW", "MODERATE", "HIGH", "CRITICAL"])
@pytest.mark.parametrize("source_type", ["SIMULATED", "ADMIN"])
@pytest.mark.parametrize("language", ["en", "ne"])
def test_every_alert_sms_fits_in_two_parts(publish, ward_a, ward_b, hazard, severity, source_type, language):
    alert = publish(hazard=hazard, severity=severity, source_type=source_type, wards=[ward_a, ward_b])
    assert sms.sms_size(sms.build_alert_sms(alert, language)).parts <= 2


def test_many_ward_names_are_replaced_by_a_count(publish, ward_a, ward_b):
    for ward in (ward_a, ward_b):
        ward.name_ne = "धेरै लामो नाम भएको परीक्षण वडा"
        ward.save()
    alert = publish(source_type="ADMIN", wards=[ward_a, ward_b])
    text = sms.build_alert_sms(alert, "ne")
    assert "[CB-DEWS] 2 वडा:" in text
    assert sms.sms_size(text).parts <= 2


# --- Who gets an SMS ---


def test_only_active_recipients_in_the_alerts_wards_get_it(fake_sms, publish, ward_a, ward_b):
    make_recipient("9800000301", [ward_a])
    make_recipient("9800000302", [ward_a, ward_b])  # in both wards: still one SMS
    make_recipient("9800000303", [ward_b])  # another ward
    make_recipient("9800000304", [ward_a], is_active=False)  # switched off
    alert = publish(source_type="ADMIN")

    assert services.deliver_sms(alert.pk) == 0
    assert fake_sms.phones() == ["9800000301", "9800000302"]


def test_simulated_alerts_go_only_to_test_recipients(fake_sms, publish, ward_a):
    make_recipient("9800000301", [ward_a], is_test=True)
    make_recipient("9800000302", [ward_a], is_test=False)  # a real person
    alert = publish(source_type="SIMULATED")

    services.deliver_sms(alert.pk)
    assert fake_sms.phones() == ["9800000301"]
    assert not AlertDelivery.objects.filter(sms_recipient__phone="9800000302").exists()


def test_real_alerts_go_to_real_and_test_recipients(fake_sms, publish, ward_a):
    make_recipient("9800000301", [ward_a], is_test=True)
    make_recipient("9800000302", [ward_a], is_test=False)
    services.deliver_sms(publish(source_type="ADMIN").pk)
    assert fake_sms.phones() == ["9800000301", "9800000302"]


def test_simulated_rule_also_applies_with_the_console_and_sparrow_providers(publish, ward_a, settings, monkeypatch):
    """The rule is applied before any provider is chosen, so it holds for every provider."""
    make_recipient("9800000302", [ward_a], is_test=False)
    alert = publish(source_type="SIMULATED")
    for provider in ("console", "sparrow"):
        settings.SMS_PROVIDER = provider
        settings.SPARROW_SMS_TOKEN, settings.SPARROW_SMS_SENDER = "test-token", "TestSender"
        with mock.patch("urllib.request.urlopen") as urlopen:
            services.deliver_sms(alert.pk)
        urlopen.assert_not_called()
    assert AlertDelivery.objects.filter(channel="SMS").count() == 0


def test_recipient_made_non_test_after_queueing_is_not_sent_a_simulated_alert(fake_sms, publish, ward_a):
    recipient = make_recipient("9800000301", [ward_a], is_test=True)
    alert = publish(source_type="SIMULATED")
    AlertDelivery.objects.create(alert=alert, sms_recipient=recipient, channel="SMS")  # queued earlier
    recipient.is_test = False
    recipient.save()

    services.deliver_sms(alert.pk)
    assert fake_sms.sent == []
    assert "only to TEST recipients" in AlertDelivery.objects.get().error


def test_delivery_row_records_the_text_and_parts(fake_sms, publish, ward_a):
    recipient = make_recipient("9800000301", [ward_a], language="ne")
    alert = publish(source_type="ADMIN")
    services.deliver_sms(alert.pk)

    delivery = AlertDelivery.objects.get()
    assert (delivery.channel, delivery.sms_recipient, delivery.device, delivery.status) == ("SMS", recipient, None, "SENT")
    assert delivery.message == fake_sms.sent[0][1] == sms.build_alert_sms(alert, "ne")
    assert delivery.sms_parts == 2 and delivery.provider_ref == "fake:1" and delivery.attempts == 1


# --- Idempotency ---


def test_running_twice_sends_only_once(fake_sms, publish, ward_a):
    make_recipient("9800000301", [ward_a])
    make_recipient("9800000302", [ward_a])
    alert = publish()

    services.deliver_sms(alert.pk)
    services.deliver_sms(alert.pk)
    send_alert_sms.apply(args=[alert.pk])

    assert len(fake_sms.sent) == 2
    assert AlertDelivery.objects.filter(channel="SMS").count() == 2


def test_push_and_sms_rows_live_side_by_side(fake_sms, fake_fcm, publish, ward_a):
    make_device("tok-a-000000000000001", [ward_a])
    make_recipient("9800000301", [ward_a])
    alert = publish()
    services.deliver_push(alert.pk)
    services.deliver_sms(alert.pk)
    assert sorted(AlertDelivery.objects.values_list("channel", "status")) == [("PUSH", "SENT"), ("SMS", "SENT")]


def test_cancelled_alert_is_not_sent(fake_sms, publish, ward_a):
    make_recipient("9800000301", [ward_a])
    alert = publish()
    alert_services.cancel_alert(alert, None, "False alarm")
    services.deliver_sms(alert.pk)
    assert fake_sms.sent == []


# --- The database rule: a delivery points to exactly one target that fits its channel ---


@pytest.mark.parametrize("channel, with_device, with_recipient", [
    ("SMS", False, False), ("SMS", True, False), ("SMS", True, True), ("PUSH", False, True), ("PUSH", False, False),
])
def test_database_refuses_a_delivery_with_the_wrong_target(publish, ward_a, channel, with_device, with_recipient):
    alert = publish()
    device = make_device("tok-a-000000000000001", [ward_a]) if with_device else None
    recipient = make_recipient("9800000301", [ward_a]) if with_recipient else None
    with pytest.raises(IntegrityError), transaction.atomic():
        AlertDelivery.objects.create(alert=alert, channel=channel, device=device, sms_recipient=recipient)


def test_database_refuses_two_sms_rows_for_one_recipient(publish, ward_a):
    alert = publish()
    recipient = make_recipient("9800000301", [ward_a])
    AlertDelivery.objects.create(alert=alert, channel="SMS", sms_recipient=recipient)
    with pytest.raises(IntegrityError), transaction.atomic():
        AlertDelivery.objects.create(alert=alert, channel="SMS", sms_recipient=recipient)


# --- The console provider ---


def test_console_provider_sends_nothing_but_records_and_logs(publish, ward_a, settings, caplog):
    settings.SMS_PROVIDER = "console"
    make_recipient("9800000301", [ward_a])
    alert = publish()
    with caplog.at_level(logging.INFO, logger="apps.notifications.sms"), mock.patch("urllib.request.urlopen") as net:
        services.deliver_sms(alert.pk)
    net.assert_not_called()

    delivery = AlertDelivery.objects.get()
    assert delivery.status == "SENT" and delivery.provider_ref.startswith("console:")
    assert "SMS NOT SENT (console provider)" in caplog.text
    assert delivery.provider_ref in caplog.text and delivery.message in caplog.text
    assert "98******01" in caplog.text and "9800000301" not in caplog.text  # the number is masked


def test_console_is_the_default_provider(settings):
    settings.SMS_PROVIDER = ""
    assert isinstance(sms.get_provider(), sms.ConsoleProvider)


# --- Failures ---


def test_permanent_failure_is_recorded(fake_sms, publish, ward_a):
    make_recipient("9800000301", [ward_a])
    fake_sms.results["9800000301"] = sms.SendResult(ok=False, error="Sparrow refused (HTTP 403, code 1007): Invalid receiver")
    make_recipient("9800000302", [ward_a])
    alert = publish()

    assert services.deliver_sms(alert.pk) == 0
    failed = AlertDelivery.objects.get(sms_recipient__phone="9800000301")
    assert failed.status == "FAILED" and "Invalid receiver" in failed.error and failed.attempts == 1
    assert AlertDelivery.objects.get(sms_recipient__phone="9800000302").status == "SENT"  # the others still go


def test_temporary_error_is_retried_until_it_works(fake_sms, publish, ward_a):
    make_recipient("9800000301", [ward_a])
    fake_sms.results["9800000301"] = [sms.SendResult(ok=False, temporary=True, error="network down"), None]
    alert = publish()

    send_alert_sms.apply(args=[alert.pk])  # eager: retries run at once
    delivery = AlertDelivery.objects.get()
    assert delivery.status == "SENT" and delivery.attempts == 2 and len(fake_sms.sent) == 2


def test_temporary_error_that_never_clears_ends_as_failed(fake_sms, publish, ward_a):
    make_recipient("9800000301", [ward_a])
    fake_sms.results["9800000301"] = [sms.SendResult(ok=False, temporary=True, error="network down")] * 10
    alert = publish()

    send_alert_sms.apply(args=[alert.pk])
    delivery = AlertDelivery.objects.get()
    assert delivery.status == "FAILED"
    assert delivery.attempts == send_alert_sms.max_retries + 1
    assert "Gave up after 6 attempts: network down" in delivery.error


def test_a_crashing_provider_does_not_stop_the_other_messages(fake_sms, publish, ward_a):
    make_recipient("9800000301", [ward_a])
    make_recipient("9800000302", [ward_a])
    original = fake_sms.send

    def send(phone, text):
        if phone == "9800000301":
            raise RuntimeError("bug")
        return original(phone, text)

    fake_sms.send = send
    alert = publish()
    assert services.deliver_sms(alert.pk, last_try=True) == 0
    assert AlertDelivery.objects.get(sms_recipient__phone="9800000301").error.endswith("RuntimeError: bug")
    assert AlertDelivery.objects.get(sms_recipient__phone="9800000302").status == "SENT"


def test_sparrow_without_settings_marks_deliveries_failed(publish, ward_a, settings):
    settings.SMS_PROVIDER = "sparrow"
    settings.SPARROW_SMS_TOKEN = ""
    make_recipient("9800000301", [ward_a])
    alert = publish()
    assert services.deliver_sms(alert.pk) == 0
    delivery = AlertDelivery.objects.get()
    assert delivery.status == "FAILED" and "SPARROW_SMS_TOKEN" in delivery.error


def test_unknown_provider_marks_deliveries_failed(publish, ward_a, settings):
    settings.SMS_PROVIDER = "carrier-pigeon"
    make_recipient("9800000301", [ward_a])
    services.deliver_sms(publish().pk)
    assert 'SMS_PROVIDER "carrier-pigeon" is unknown' in AlertDelivery.objects.get().error


# --- The Sparrow provider (the network call is replaced; never really sent) ---


def response(body):
    answer = mock.MagicMock()
    answer.__enter__.return_value.read.return_value = json.dumps(body).encode()
    return answer


def http_error(code, body):
    return urllib.error.HTTPError("https://api.sparrowsms.com/v2/sms/", code, "x", {}, io.BytesIO(json.dumps(body).encode()))


@pytest.fixture
def sparrow():
    return sms.SparrowProvider("test-token", "TestSender", "https://api.sparrowsms.com/v2/sms/")


def test_sparrow_sends_the_documented_fields(sparrow):
    ok = {"count": 1, "response_code": 200, "response": "1 mesages has been queued for delivery"}
    with mock.patch("urllib.request.urlopen", return_value=response(ok)) as urlopen:
        result = sparrow.send("9800000301", "नमस्ते")
    request = urlopen.call_args.args[0]
    assert request.full_url == "https://api.sparrowsms.com/v2/sms/" and request.get_method() == "POST"
    from urllib.parse import parse_qs
    assert parse_qs(request.data.decode()) == {
        "token": ["test-token"], "from": ["TestSender"], "to": ["9800000301"], "text": ["नमस्ते"],
    }
    assert result.ok and result.provider_ref == "sparrow:queued count=1"


@pytest.mark.parametrize("code, body, temporary, words", [
    (403, {"response_code": 1007, "response": "Invalid Receiver"}, False, "Invalid receiver"),
    (403, {"response_code": 1013, "response": "Insufficient Credits"}, False, "Insufficient credits: check the Sparrow settings"),
    (503, {}, True, "Sparrow HTTP 503"),
])
def test_sparrow_errors(sparrow, code, body, temporary, words):
    with mock.patch("urllib.request.urlopen", side_effect=http_error(code, body)):
        result = sparrow.send("9800000301", "Test")
    assert not result.ok and result.temporary == temporary and words in result.error


def test_sparrow_network_error_is_temporary(sparrow):
    with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("no route")):
        result = sparrow.send("9800000301", "Test")
    assert not result.ok and result.temporary


def test_sparrow_never_sends_to_the_seeded_demo_numbers(sparrow):
    with mock.patch("urllib.request.urlopen") as urlopen:
        result = sparrow.send("9800000201", "Test")
    urlopen.assert_not_called()
    assert not result.ok and not result.temporary and "demo number" in result.error


# --- Queued when an alert is published ---


def test_publishing_queues_the_sms_task_after_commit(publish, django_capture_on_commit_callbacks):
    with mock.patch("apps.alerts.services.send_alert_sms") as sms_task, mock.patch("apps.alerts.services.send_alert_push"):
        with django_capture_on_commit_callbacks(execute=True):
            alert = publish()
    sms_task.delay.assert_called_once_with(alert.pk)
