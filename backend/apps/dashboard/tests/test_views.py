"""Tests for /api/dashboard/overview/ and /api/dashboard/rainfall/. All data is made up."""
from datetime import date, timedelta

import pytest
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.alerts.tests.conftest import make_alert  # noqa: F401  (fixture)
from apps.alerts.tests.conftest import officer  # noqa: F401  (fixture)
from apps.alerts.tests.conftest import second_officer  # noqa: F401  (fixture)
from apps.alerts import services
from apps.alerts.models import Alert
from apps.monitoring.models import IngestionRun, MonitoringPoint, Reading
from apps.notifications.models import AlertDelivery, Device, SmsRecipient
from apps.risk.models import Threshold

pytestmark = pytest.mark.django_db


def hours_ago(hours):
    return timezone.now() - timedelta(hours=hours)


# --- Who may read ---


@pytest.mark.parametrize("url", ["/api/dashboard/overview/", "/api/dashboard/rainfall/?ward=1"])
def test_citizens_and_visitors_are_refused(api, login_as, url):
    assert api.get(url).status_code == 401
    login_as("CITIZEN")
    assert api.get(url).status_code == 403


@pytest.mark.parametrize("role", ["COORDINATOR", "AUTHORITY", "ADMIN"])
def test_staff_roles_can_read_the_overview(api, login_as, role):
    login_as(role)
    assert api.get("/api/dashboard/overview/").status_code == 200


# --- Overview ---


def test_overview_counts_alerts_waiting_for_a_decision(api, login_as, make_alert):
    login_as("AUTHORITY")
    make_alert()
    make_alert()
    expired = make_alert()
    Alert.objects.filter(pk=expired.pk).update(expires_at=hours_ago(1))
    make_alert("APPROVED")
    make_alert("PUBLISHED")
    make_alert("CANCELLED")

    alerts = api.get("/api/dashboard/overview/").json()["alerts"]

    assert alerts == {"drafts_awaiting": 2, "drafts_expired": 1, "approved_awaiting_publish": 1, "active": 1}


def test_overview_counts_old_drafts_from_anyone_until_they_are_cancelled(api, login_as, make_alert, second_officer):
    """A draft counts however old it is and whoever made it (an officer, another officer or the
    risk engine). It stops counting only when it is cancelled, approved or past its expiry time."""
    login_as("AUTHORITY")
    old = make_alert()
    Alert.objects.filter(pk=old.pk).update(created_at=hours_ago(24 * 10))
    Alert.objects.filter(pk=make_alert().pk).update(created_by=second_officer)
    Alert.objects.filter(pk=make_alert().pk).update(created_by=None, source_type="AUTO_THRESHOLD")

    assert api.get("/api/dashboard/overview/").json()["alerts"]["drafts_awaiting"] == 3

    services.cancel_alert(old, second_officer, "Not needed")
    assert api.get("/api/dashboard/overview/").json()["alerts"]["drafts_awaiting"] == 2


def test_overview_shows_ingestion_health(api, login_as):
    login_as("AUTHORITY")
    old_failure = IngestionRun.objects.create(source="MODELLED", status="FAILED", error="old")
    IngestionRun.objects.filter(pk=old_failure.pk).update(started_at=hours_ago(30))
    failed = IngestionRun.objects.create(source="MODELLED", status="FAILED", error="Timeout", finished_at=timezone.now())
    IngestionRun.objects.filter(pk=failed.pk).update(started_at=hours_ago(2))
    ok = IngestionRun.objects.create(source="MODELLED", status="SUCCESS", records_saved=96, finished_at=timezone.now())

    health = api.get("/api/dashboard/overview/").json()["ingestion"]

    assert health["last_run"]["id"] == ok.pk and health["last_run"]["status"] == "SUCCESS"
    assert health["last_success_at"] is not None
    assert health["runs_24h"] == 2
    assert health["by_status_24h"] == {"RUNNING": 0, "SUCCESS": 1, "PARTIAL": 0, "FAILED": 1}
    assert [r["id"] for r in health["recent_failures"]] == [failed.pk]  # the 30-hour-old one is left out
    assert health["recent_failures"][0]["error"] == "Timeout"


def test_overview_with_no_data_at_all(api, login_as):
    login_as("AUTHORITY")
    data = api.get("/api/dashboard/overview/").json()

    assert data["ingestion"]["last_run"] is None
    assert data["ingestion"]["last_success_at"] is None
    assert data["push_24h"] == {"sent": 0, "failed": 0, "queued": 0, "active_devices": 0}


def test_overview_counts_push_deliveries_of_the_last_24_hours(api, login_as, make_alert):
    login_as("AUTHORITY")
    alert = make_alert("PUBLISHED")
    for i, status in enumerate(["SENT", "SENT", "FAILED", "QUEUED", "SENT"]):
        device = Device.objects.create(push_id=f"sim-{i}", platform="ANDROID")
        delivery = AlertDelivery.objects.create(alert=alert, device=device, channel="PUSH", status=status)
        if i == 4:
            AlertDelivery.objects.filter(pk=delivery.pk).update(created_at=hours_ago(25))
    # An SMS delivery is counted separately (sms_24h), not as a push.
    recipient = SmsRecipient.objects.create(name="Test", phone="9800000301", consent_given_on=date(2026, 12, 1))
    AlertDelivery.objects.create(alert=alert, sms_recipient=recipient, channel="SMS", status="SENT")

    push = api.get("/api/dashboard/overview/").json()["push_24h"]

    assert push == {"sent": 2, "failed": 1, "queued": 1, "active_devices": 5}


# --- Rainfall ---


@pytest.fixture
def point(ward_a):
    return MonitoringPoint.objects.create(name="Test point A", location=Point(83.975, 28.205, srid=4326))


def test_rainfall_returns_72_hours_back_and_24_ahead(api, login_as, ward_a, point):
    login_as("COORDINATOR")
    now = timezone.now().replace(minute=0, second=0, microsecond=0)
    for hours, mm, forecast in [(80, 9.0, False), (70, 1.0, False), (1, 2.0, False), (-3, 4.0, True), (-30, 7.0, True)]:
        Reading.objects.create(point=point, source="MODELLED", observed_at=now - timedelta(hours=hours),
                               rainfall_mm=mm, is_forecast=forecast)
    Reading.objects.create(point=point, source="SIMULATED", observed_at=now - timedelta(hours=1), rainfall_mm=80)
    # an old forecast for an hour that has passed is replaced by the observed value
    Reading.objects.create(point=point, source="MODELLED", observed_at=now - timedelta(hours=1), rainfall_mm=5, is_forecast=True)

    data = api.get("/api/dashboard/rainfall/", {"ward": ward_a.pk}).json()

    values = [(s["rainfall_mm"], s["source"], s["is_forecast"]) for s in data["series"]]
    assert values == [(1.0, "MODELLED", False), (2.0, "MODELLED", False), (80.0, "SIMULATED", False), (4.0, "MODELLED", True)]
    assert data["ward"]["name_en"] == ward_a.name_en
    assert (data["past_hours"], data["forecast_hours"]) == (72, 24)


def test_rainfall_uses_the_highest_point_in_the_ward(api, login_as, ward_a, point):
    login_as("AUTHORITY")
    second = MonitoringPoint.objects.create(name="Test point A2", location=Point(83.972, 28.202, srid=4326))
    hour = timezone.now().replace(minute=0, second=0, microsecond=0)
    Reading.objects.create(point=point, source="MODELLED", observed_at=hour, rainfall_mm=3)
    Reading.objects.create(point=second, source="MODELLED", observed_at=hour, rainfall_mm=6)

    series = api.get("/api/dashboard/rainfall/", {"ward": ward_a.pk}).json()["series"]

    assert [s["rainfall_mm"] for s in series] == [6.0]


def test_rainfall_lists_the_active_thresholds_for_the_ward(api, login_as, ward_a, ward_b):
    login_as("AUTHORITY")
    own = Threshold.objects.create(ward=ward_a, hazard="FLOOD", metric="RAIN_1H", moderate_mm=20, high_mm=40, critical_mm=60)
    Threshold.objects.create(ward=ward_b, hazard="FLOOD", metric="RAIN_24H", moderate_mm=1, high_mm=2, critical_mm=3)

    thresholds = api.get("/api/dashboard/rainfall/", {"ward": ward_a.pk}).json()["thresholds"]

    by_key = {(t["hazard"], t["metric"]): t for t in thresholds}
    assert by_key[("FLOOD", "RAIN_1H")]["id"] == own.pk  # the ward's own replaces the default
    assert by_key[("LANDSLIDE", "RAIN_1H")]["ward"] is None  # the default
    assert ("LANDSLIDE", "RAIN_24H") not in by_key  # inactive
    assert ("FLOOD", "RAIN_24H") not in by_key  # another ward's


def test_rainfall_needs_a_valid_ward(api, login_as):
    login_as("AUTHORITY")
    assert api.get("/api/dashboard/rainfall/").status_code == 400
    assert api.get("/api/dashboard/rainfall/", {"ward": 999}).status_code == 400
