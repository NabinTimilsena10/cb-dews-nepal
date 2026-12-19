"""Tests for /api/alerts/: who can do what, and what the public can see."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.alerts import services
from apps.alerts.models import Alert
from apps.audit.models import AuditLog

pytestmark = pytest.mark.django_db


def new_alert_json(ward, **changes):
    data = {
        "title_en": "API flood alert", "title_ne": "एपीआई बाढी चेतावनी",
        "message_en": "Test.", "message_ne": "परीक्षण।",
        "instructions_en": "Move to higher ground.", "instructions_ne": "अग्लो ठाउँमा जानुहोस्।",
        "hazard": "FLOOD", "severity": "HIGH", "source_type": "SIMULATED",
        "wards": [ward.id], "expires_at": (timezone.now() + timedelta(hours=6)).isoformat(),
    }
    data.update(changes)
    return data


def active_ids(api, **params):
    response = api.get("/api/alerts/active/", params)
    assert response.status_code == 200
    return {alert["id"] for alert in response.json()}


# --- Staff flow ---

def test_authority_full_flow_through_the_api(api, login_as, ward_a):
    login_as("AUTHORITY")
    created = api.post("/api/alerts/", new_alert_json(ward_a), format="json")
    assert created.status_code == 201, created.json()
    alert_id = created.json()["id"]
    assert created.json()["status"] == "DRAFT"

    assert api.patch(f"/api/alerts/{alert_id}/", {"severity": "CRITICAL"}, format="json").status_code == 200
    assert api.post(f"/api/alerts/{alert_id}/approve/").json()["status"] == "APPROVED"
    assert api.post(f"/api/alerts/{alert_id}/publish/").json()["status"] == "PUBLISHED"
    assert alert_id in active_ids(api)

    cancelled = api.post(f"/api/alerts/{alert_id}/cancel/", {"reason": "Water receded"}, format="json")
    assert cancelled.json()["status"] == "CANCELLED"
    assert alert_id not in active_ids(api)


def test_invalid_transition_returns_400_with_reason(api, login_as, make_alert):
    login_as("ADMIN")
    alert = make_alert()
    response = api.post(f"/api/alerts/{alert.id}/publish/")
    assert response.status_code == 400
    assert "cannot go from DRAFT to PUBLISHED" in response.json()["detail"]


@pytest.mark.parametrize("body", [{}, {"reason": ""}, {"reason": "   "}])
def test_cancel_without_reason_returns_400(api, login_as, make_alert, body):
    login_as("AUTHORITY")
    alert = make_alert("PUBLISHED")
    assert api.post(f"/api/alerts/{alert.id}/cancel/", body, format="json").status_code == 400
    alert.refresh_from_db()
    assert alert.status == "PUBLISHED"


@pytest.mark.parametrize("missing", ["source_name", "source_url"])
def test_official_without_source_is_rejected(api, login_as, ward_a, missing):
    login_as("AUTHORITY")
    data = new_alert_json(ward_a, source_type="OFFICIAL", source_name="DHM", source_url="https://www.dhm.gov.np/")
    del data[missing]
    response = api.post("/api/alerts/", data, format="json")
    assert response.status_code == 400
    assert missing in response.json()


def test_changing_a_draft_to_official_without_source_is_rejected(api, login_as, make_alert):
    login_as("AUTHORITY")
    alert = make_alert()
    response = api.patch(f"/api/alerts/{alert.id}/", {"source_type": "OFFICIAL"}, format="json")
    assert response.status_code == 400


def test_new_alert_needs_wards_and_a_future_expiry(api, login_as, ward_a):
    login_as("AUTHORITY")
    past = (timezone.now() - timedelta(hours=1)).isoformat()
    assert api.post("/api/alerts/", new_alert_json(ward_a, wards=[]), format="json").status_code == 400
    assert api.post("/api/alerts/", new_alert_json(ward_a, expires_at=past), format="json").status_code == 400


def test_status_cannot_be_set_by_editing(api, login_as, ward_a):
    login_as("AUTHORITY")
    response = api.post("/api/alerts/", new_alert_json(ward_a, status="PUBLISHED"), format="json")
    assert response.json()["status"] == "DRAFT"


def test_published_alert_cannot_be_edited(api, login_as, make_alert):
    login_as("AUTHORITY")
    alert = make_alert("PUBLISHED")
    response = api.patch(f"/api/alerts/{alert.id}/", {"title_en": "Changed"}, format="json")
    assert response.status_code == 400
    assert "Only DRAFT" in response.json()["detail"]


def test_staff_list_filters_by_status(api, login_as, make_alert):
    login_as("ADMIN")
    draft, published = make_alert(), make_alert("PUBLISHED")
    ids = {alert["id"] for alert in api.get("/api/alerts/", {"status": "DRAFT"}).json()}
    assert ids == {draft.id}


def test_second_approver_setting_through_the_api(api, login_as, ward_a, settings):
    settings.ALERT_REQUIRE_SECOND_APPROVER = True
    login_as("AUTHORITY")
    alert_id = api.post("/api/alerts/", new_alert_json(ward_a), format="json").json()["id"]
    response = api.post(f"/api/alerts/{alert_id}/approve/")
    assert response.status_code == 400
    assert "second person" in response.json()["detail"]

    login_as("ADMIN")  # a different person
    assert api.post(f"/api/alerts/{alert_id}/approve/").json()["status"] == "APPROVED"


def test_api_actions_are_audit_logged_with_the_user(api, login_as, ward_a):
    user = login_as("AUTHORITY")
    alert_id = api.post("/api/alerts/", new_alert_json(ward_a), format="json").json()["id"]
    api.post(f"/api/alerts/{alert_id}/approve/")
    actions = list(AuditLog.objects.filter(actor=user, target_id=str(alert_id)).values_list("action", flat=True))
    assert sorted(actions) == ["alert.approve", "alert.create"]


# --- Who may do what ---

@pytest.mark.parametrize("role", ["CITIZEN", "COORDINATOR"])
def test_other_roles_cannot_create_approve_publish_or_cancel(api, login_as, make_alert, ward_a, role):
    login_as(role)
    draft, approved = make_alert(), make_alert("APPROVED")
    assert api.post("/api/alerts/", new_alert_json(ward_a), format="json").status_code == 403
    # Ward coordinators may READ the dashboard list (drafts included); citizens may not.
    assert api.get("/api/alerts/").status_code == (200 if role == "COORDINATOR" else 403)
    assert api.post(f"/api/alerts/{draft.id}/approve/").status_code == 403
    assert api.post(f"/api/alerts/{approved.id}/publish/").status_code == 403
    assert api.post(f"/api/alerts/{draft.id}/cancel/", {"reason": "x"}, format="json").status_code == 403
    assert api.patch(f"/api/alerts/{draft.id}/", {"title_en": "x"}, format="json").status_code == 403
    assert Alert.objects.get(pk=draft.pk).status == "DRAFT"


def test_visitors_must_log_in_for_staff_endpoints(api, make_alert, ward_a):
    assert api.post("/api/alerts/", new_alert_json(ward_a), format="json").status_code == 401
    assert api.post(f"/api/alerts/{make_alert().id}/approve/").status_code == 401


# --- Public view ---

def test_public_sees_only_active_published_alerts(api, make_alert):
    published = make_alert("PUBLISHED")
    for status in ["DRAFT", "APPROVED", "CANCELLED"]:
        make_alert(status)
    cancelled_after_publishing = make_alert("PUBLISHED")
    services.cancel_alert(cancelled_after_publishing, None, "Test")
    expired = make_alert("PUBLISHED")
    Alert.objects.filter(pk=expired.pk).update(expires_at=timezone.now() - timedelta(minutes=1))

    assert active_ids(api) == {published.id}


def test_public_alert_shows_source_severity_languages_and_expiry(api, make_alert):
    make_alert("PUBLISHED")
    alert = api.get("/api/alerts/active/").json()[0]
    for field in ["source_type", "severity", "title_en", "title_ne", "message_en", "message_ne",
                  "instructions_en", "instructions_ne", "expires_at"]:
        assert alert[field], field
    assert alert["source_type"] == "SIMULATED"
    assert "created_by" not in alert  # staff details stay private


def test_public_detail_shows_published_but_hides_drafts_and_cancelled(api, make_alert):
    assert api.get(f"/api/alerts/{make_alert('PUBLISHED').id}/").status_code == 200
    assert api.get(f"/api/alerts/{make_alert('DRAFT').id}/").status_code == 404
    assert api.get(f"/api/alerts/{make_alert('CANCELLED').id}/").status_code == 404


def test_citizen_also_gets_the_public_view(api, login_as, make_alert):
    login_as("CITIZEN")
    assert api.get(f"/api/alerts/{make_alert('DRAFT').id}/").status_code == 404


def test_active_filter_by_ward(api, make_alert, ward_a, ward_b):
    in_a = make_alert("PUBLISHED")
    in_b = make_alert("PUBLISHED", wards=[ward_b])
    assert active_ids(api, ward=ward_a.id) == {in_a.id}
    assert active_ids(api, ward=ward_b.id) == {in_b.id}
    assert active_ids(api) == {in_a.id, in_b.id}


def test_active_filter_by_lat_lng(api, make_alert, ward_a, ward_b):
    in_a = make_alert("PUBLISHED")
    in_b = make_alert("PUBLISHED", wards=[ward_b])
    assert active_ids(api, lat=28.205, lng=83.975) == {in_a.id}  # inside ward_a
    assert active_ids(api, lat=28.220, lng=83.990) == {in_b.id}  # inside ward_b
    assert active_ids(api, lat=27.7172, lng=85.3240) == set()  # Kathmandu: outside every ward


@pytest.mark.parametrize(
    "params", [{"lat": 28.2}, {"lng": 83.9}, {"lat": 91, "lng": 83.9}, {"ward": "abc"},
               {"ward": 1, "lat": 28.2, "lng": 83.9}],
)
def test_active_rejects_bad_filters(api, params):
    assert api.get("/api/alerts/active/", params).status_code == 400
