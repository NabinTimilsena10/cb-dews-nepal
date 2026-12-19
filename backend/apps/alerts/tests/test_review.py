"""Tests for the dashboard's alert endpoints: GET /api/alerts/<id>/review/, allowed actions,
the ward filter, read-only coordinators and the AUTO_THRESHOLD label."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.alerts import services
from apps.alerts.models import Alert
from apps.notifications.models import AlertDelivery, Device
from apps.risk.models import RiskAssessment, Threshold

from .test_api import new_alert_json

pytestmark = pytest.mark.django_db


def review(api, alert):
    response = api.get(f"/api/alerts/{alert.pk}/review/")
    assert response.status_code == 200, response.content
    return response.json()


# --- Allowed actions (the buttons the dashboard shows) ---


@pytest.mark.parametrize(
    "status, expected",
    [
        ("DRAFT", ["edit", "approve", "cancel"]),
        ("APPROVED", ["publish", "cancel"]),
        ("PUBLISHED", ["cancel"]),
        ("CANCELLED", []),
    ],
)
def test_allowed_actions_follow_the_alert_rules(api, login_as, make_alert, status, expected):
    login_as("AUTHORITY")
    assert review(api, make_alert(status))["allowed_actions"] == expected


def test_expired_approved_alert_cannot_be_published(api, login_as, make_alert):
    login_as("ADMIN")
    alert = make_alert("APPROVED")
    Alert.objects.filter(pk=alert.pk).update(expires_at=timezone.now() - timedelta(minutes=1))

    assert review(api, alert)["allowed_actions"] == ["cancel"]


def test_second_approver_rule_hides_approve_for_the_creator(api, make_alert, officer, second_officer, settings):
    settings.ALERT_REQUIRE_SECOND_APPROVER = True
    alert = make_alert()  # created by officer

    api.force_authenticate(officer)
    assert "approve" not in review(api, alert)["allowed_actions"]
    api.force_authenticate(second_officer)
    assert "approve" in review(api, alert)["allowed_actions"]


def test_coordinator_can_read_but_has_no_actions(api, login_as, make_alert, ward_a):
    login_as("COORDINATOR")
    draft = make_alert()

    assert review(api, draft)["allowed_actions"] == []
    assert [a["id"] for a in api.get("/api/alerts/").json()] == [draft.pk]
    assert api.post("/api/alerts/", new_alert_json(ward_a), format="json").status_code == 403
    assert api.post(f"/api/alerts/{draft.pk}/approve/").status_code == 403


@pytest.mark.parametrize("role, code", [("CITIZEN", 403), (None, 401)])
def test_citizens_and_visitors_cannot_open_the_review(api, login_as, make_alert, role, code):
    if role:
        login_as(role)
    assert api.get(f"/api/alerts/{make_alert().pk}/review/").status_code == code


# --- Content of the review ---


def test_review_shows_both_languages_wards_and_people(api, login_as, make_alert, officer, ward_a):
    login_as("AUTHORITY")
    data = review(api, make_alert("APPROVED"))

    assert data["alert"]["title_en"] and data["alert"]["title_ne"]
    assert data["wards"] == [{"id": ward_a.pk, "name_en": ward_a.name_en, "name_ne": ward_a.name_ne}]
    assert data["created_by"] == {"id": officer.pk, "full_name": "Officer One", "role": "AUTHORITY"}
    assert data["approved_by"]["id"] == officer.pk
    assert data["risk_assessments"] == []  # written by a person: no "why"


def test_review_counts_the_phones_a_publish_would_reach(api, login_as, make_alert, ward_a, ward_b):
    login_as("AUTHORITY")
    alert = make_alert(wards=[ward_a, ward_b])
    for i, wards in enumerate([[ward_a], [ward_a, ward_b], [ward_b]]):
        Device.objects.create(push_id=f"sim-{i}", platform="ANDROID").wards.set(wards)
    Device.objects.create(push_id="sim-off", platform="ANDROID", is_active=False).wards.set([ward_a])

    devices = review(api, alert)["target_devices"]

    assert devices["total"] == 3  # the phone in both wards counts once; the inactive one not at all
    assert {w["ward"]: w["devices"] for w in devices["by_ward"]} == {ward_a.pk: 2, ward_b.pk: 2}


def test_review_counts_deliveries_by_channel_and_status(api, login_as, make_alert, ward_a):
    login_as("AUTHORITY")
    alert = make_alert("PUBLISHED")
    for i, status in enumerate(["SENT", "SENT", "FAILED"]):
        device = Device.objects.create(push_id=f"sim-{i}", platform="ANDROID")
        AlertDelivery.objects.create(alert=alert, device=device, channel="PUSH", status=status)

    deliveries = review(api, alert)["deliveries"]

    assert deliveries["PUSH"] == {"QUEUED": 0, "SENT": 2, "FAILED": 1}
    assert deliveries["SMS"] == {"QUEUED": 0, "SENT": 0, "FAILED": 0}


def test_review_of_an_automatic_draft_explains_why(api, login_as, ward_a):
    login_as("AUTHORITY")
    threshold = Threshold.objects.get(ward=None, hazard="FLOOD", metric="RAIN_1H")  # seeded 25/50/75
    alert = services.create_alert(None, {
        "title_en": "[SIMULATED] CRITICAL flood risk", "title_ne": "[SIMULATED] बाढी",
        "message_en": "m", "message_ne": "m", "instructions_en": "i", "instructions_ne": "i",
        "hazard": "FLOOD", "severity": "CRITICAL", "source_type": "SIMULATED",
        "source_name": "CB-DEWS threshold engine", "wards": [ward_a],
        "expires_at": timezone.now() + timedelta(hours=6),
    })
    trigger = {
        "rule": "FLOOD RAIN_1H >= 75.0 mm is CRITICAL", "metric": "RAIN_1H", "value": 80.0,
        "threshold": 75.0, "level": "CRITICAL", "data_source": "SIMULATED", "threshold_id": threshold.pk,
    }
    RiskAssessment.objects.create(
        ward=ward_a, hazard="FLOOD", level="CRITICAL", assessed_at=timezone.now(),
        metrics={"SIMULATED": {"RAIN_1H": 80.0}}, triggered_by=[trigger], data_source="SIMULATED",
        data_until=timezone.now(), alert=alert,
    )

    [why] = review(api, alert)["risk_assessments"]

    assert why["level"] == "CRITICAL" and why["data_source"] == "SIMULATED"
    assert why["metrics"] == {"SIMULATED": {"RAIN_1H": 80.0}}
    assert why["triggered_by"][0]["value"] == 80.0
    assert why["thresholds"] == [{
        "id": threshold.pk, "hazard": "FLOOD", "metric": "RAIN_1H", "ward": None,
        "moderate_mm": 25.0, "high_mm": 50.0, "critical_mm": 75.0, "notes": threshold.notes,
    }]


# --- List filters ---


def test_list_filters_by_ward_newest_first(api, login_as, make_alert, ward_a, ward_b):
    login_as("AUTHORITY")
    a1 = make_alert(wards=[ward_a])
    make_alert(wards=[ward_b])
    a3 = make_alert(wards=[ward_a, ward_b])

    ids = [a["id"] for a in api.get("/api/alerts/", {"wards": ward_a.pk}).json()]

    assert ids == [a3.pk, a1.pk]


def test_list_filters_by_source_type_and_hazard(api, login_as, make_alert):
    login_as("AUTHORITY")
    simulated = make_alert(hazard="LANDSLIDE")
    make_alert(source_type="ADMIN", hazard="LANDSLIDE")
    make_alert(hazard="FLOOD")

    response = api.get("/api/alerts/", {"source_type": "SIMULATED", "hazard": "LANDSLIDE"})

    assert [a["id"] for a in response.json()] == [simulated.pk]


# --- AUTO_THRESHOLD is reserved for the engine (decision D4) ---


def test_a_person_cannot_label_an_alert_auto_threshold(api, login_as, ward_a):
    login_as("AUTHORITY")
    response = api.post("/api/alerts/", new_alert_json(ward_a, source_type="AUTO_THRESHOLD"), format="json")

    assert response.status_code == 400
    assert "source_type" in response.json()


def test_an_engine_draft_keeps_its_label_when_edited(api, login_as, ward_a):
    login_as("AUTHORITY")
    data = {key: value for key, value in new_alert_json(ward_a).items()}
    data.update(source_type="AUTO_THRESHOLD", wards=[ward_a], expires_at=timezone.now() + timedelta(hours=6))
    draft = services.create_alert(None, data)

    ok = api.patch(f"/api/alerts/{draft.pk}/", {"title_en": "Edited", "source_type": "AUTO_THRESHOLD"}, format="json")
    changed = api.patch(f"/api/alerts/{draft.pk}/", {"source_type": "ADMIN"}, format="json")

    assert ok.status_code == 200
    assert changed.status_code == 400
