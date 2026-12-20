"""The staff API for SMS recipients, the SMS numbers on the alert review and the overview,
and the seed command. All names and numbers are SIMULATED test data."""
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.notifications import services
from apps.notifications.models import SmsRecipient

from .test_sms import fake_sms, make_recipient  # noqa: F401  (fake_sms is a fixture)

pytestmark = pytest.mark.django_db
URL = "/api/sms-recipients/"


def body(ward, **changes):
    data = {
        "name": "Test Coordinator", "phone": "+977 980-0000301", "language": "ne", "wards": [ward.pk],
        "role_note": "ward coordinator", "consent_given_on": str(timezone.localdate()), "is_test": True,
    }
    data.update(changes)
    return data


@pytest.mark.parametrize("role", ["AUTHORITY", "ADMIN"])
def test_staff_can_add_a_recipient(api, login_as, ward_a, role):
    user = login_as(role)
    answer = api.post(URL, body(ward_a), format="json")
    assert answer.status_code == 201, answer.data
    recipient = SmsRecipient.objects.get()
    assert recipient.phone == "9800000301"  # +977, spaces and dashes removed
    assert recipient.added_by == user and answer.data["added_by_name"] == role
    assert answer.data["wards"] == [ward_a.pk] and answer.data["is_active"] is True
    entry = AuditLog.objects.get(action="sms_recipient.create")
    assert entry.actor == user and "9800000301" not in str(entry.details)


@pytest.mark.parametrize("role", ["CITIZEN", "COORDINATOR"])
def test_others_cannot_read_or_add_recipients(api, login_as, ward_a, role):
    login_as(role)
    assert api.get(URL).status_code == 403
    assert api.post(URL, body(ward_a), format="json").status_code == 403


def test_not_logged_in_is_refused(api):
    assert api.get(URL).status_code == 401


@pytest.mark.parametrize("field, value, words", [
    ("phone", "9500000301", "96, 97 or 98"),  # not a mobile prefix
    ("phone", "98000003", "10 digits"),
    ("phone", "01-4200000", "10 digits"),
    ("consent_given_on", "", "wrong format"),
    ("wards", [], "may not be empty"),
    ("name", "   ", "may not be blank"),
    ("language", "fr", "not a valid choice"),
])
def test_bad_input_is_refused(api, login_as, ward_a, field, value, words):
    login_as("AUTHORITY")
    answer = api.post(URL, body(ward_a, **{field: value}), format="json")
    assert answer.status_code == 400
    assert words in str(answer.data[field])


def test_consent_is_required_and_not_in_the_future(api, login_as, ward_a):
    login_as("AUTHORITY")
    data = body(ward_a)
    del data["consent_given_on"]
    assert "required" in str(api.post(URL, data, format="json").data["consent_given_on"])
    tomorrow = str(timezone.localdate() + timedelta(days=1))
    answer = api.post(URL, body(ward_a, consent_given_on=tomorrow), format="json")
    assert "cannot be in the future" in str(answer.data["consent_given_on"])


def test_a_number_can_be_added_only_once(api, login_as, ward_a):
    login_as("AUTHORITY")
    api.post(URL, body(ward_a), format="json")
    answer = api.post(URL, body(ward_a, phone="9800000301"), format="json")
    assert answer.status_code == 400 and "already exists" in str(answer.data["phone"])


def test_edit_and_deactivate_are_audited_and_delete_is_not_possible(api, login_as, ward_a, ward_b):
    login_as("AUTHORITY")
    recipient = make_recipient("9800000301", [ward_a])
    url = f"{URL}{recipient.pk}/"

    answer = api.patch(url, {"wards": [ward_a.pk, ward_b.pk], "phone": "9800000301"}, format="json")
    assert answer.status_code == 200 and answer.data["wards"] == [ward_a.pk, ward_b.pk]  # own number is not "taken"
    assert api.patch(url, {"is_active": False}, format="json").data["is_active"] is False
    assert api.patch(url, {"is_active": True}, format="json").data["is_active"] is True
    assert list(AuditLog.objects.order_by("id").values_list("action", flat=True)) == [
        "sms_recipient.update", "sms_recipient.deactivate", "sms_recipient.activate",
    ]
    assert api.delete(url).status_code == 405
    assert SmsRecipient.objects.filter(pk=recipient.pk).exists()


def test_list_can_be_filtered(api, login_as, ward_a):
    login_as("ADMIN")
    make_recipient("9800000301", [ward_a], is_test=True, name="A")
    make_recipient("9800000302", [ward_a], is_test=False, is_active=False, name="B")
    assert [r["name"] for r in api.get(URL).data] == ["A", "B"]  # active first
    assert [r["name"] for r in api.get(f"{URL}?is_active=false").data] == ["B"]
    assert [r["name"] for r in api.get(f"{URL}?is_test=true").data] == ["A"]


# --- The alert review: who a publish would reach by SMS ---


def test_review_counts_sms_recipients_and_parts(api, login_as, publish, ward_a, ward_b):
    login_as("COORDINATOR")  # may read the review, but sees no phone numbers
    make_recipient("9800000301", [ward_a], language="en")
    make_recipient("9800000302", [ward_a, ward_b], language="ne")
    make_recipient("9800000303", [ward_a], is_test=False)  # not reached by a SIMULATED alert
    alert = publish(source_type="SIMULATED", wards=[ward_a, ward_b])

    target = api.get(f"/api/alerts/{alert.pk}/review/").data["target_sms"]
    assert target["total"] == 2 and target["test_only"] is True
    assert target["parts"] == 1 + 2  # English 1 part, Nepali 2 parts
    assert [w["recipients"] for w in target["by_ward"]] == [2, 1]
    assert [p["language"] for p in target["preview"]] == ["en", "ne"]
    assert target["preview"][0]["text"].startswith("DEMO, NOT REAL: [CB-DEWS]")
    assert "9800000301" not in str(target)


def test_review_for_a_real_alert_counts_all_active_recipients(api, login_as, publish, ward_a):
    login_as("AUTHORITY")
    make_recipient("9800000301", [ward_a], is_test=True)
    make_recipient("9800000302", [ward_a], is_test=False)
    make_recipient("9800000303", [ward_a], is_test=False, is_active=False)
    alert = publish(source_type="ADMIN")
    target = api.get(f"/api/alerts/{alert.pk}/review/").data["target_sms"]
    assert (target["total"], target["test_only"]) == (2, False)


def test_review_and_overview_count_sms_deliveries(api, login_as, publish, ward_a, fake_sms):  # noqa: F811
    login_as("AUTHORITY")
    make_recipient("9800000301", [ward_a], language="ne")
    make_recipient("9800000302", [ward_a], language="en", is_active=True)
    alert = publish()
    services.deliver_sms(alert.pk)

    review = api.get(f"/api/alerts/{alert.pk}/review/").data
    assert review["deliveries"]["SMS"] == {"QUEUED": 0, "SENT": 2, "FAILED": 0}
    overview = api.get("/api/dashboard/overview/").data["sms_24h"]
    assert overview == {
        "sent": 2, "failed": 0, "queued": 0, "parts_sent": 3, "active_recipients": 2,
        "active_test_recipients": 2, "provider": "console",
    }


# --- Seeding ---


def test_seed_adds_two_test_recipients_once(ward_a, ward_b):
    ward_a.name_en, ward_b.name_en = "Demo Ward A", "Demo Ward B"
    ward_a.save()
    ward_b.save()
    call_command("seed_sms_recipients")
    call_command("seed_sms_recipients")  # again: nothing new

    recipients = SmsRecipient.objects.order_by("phone")
    assert [r.phone for r in recipients] == ["9800000201", "9800000202"]
    assert all(r.is_test and r.is_active and "TEST" in r.name and "TEST" in r.role_note for r in recipients)
    assert [r.language for r in recipients] == ["en", "ne"]
    assert [sorted(w.name_en for w in r.wards.all()) for r in recipients] == [["Demo Ward A"], ["Demo Ward A", "Demo Ward B"]]
    assert AuditLog.objects.filter(action="sms_recipient.create").count() == 2
