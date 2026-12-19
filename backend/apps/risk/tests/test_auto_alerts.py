"""Tests for automatic DRAFT alerts: never published, no duplicates, escalation."""
from datetime import timedelta
from unittest import mock

import pytest

from apps.alerts import services as alert_services
from apps.alerts.models import Alert
from apps.alerts.tests.conftest import alert_data
from apps.audit.models import AuditLog

from .conftest import NOW, rain, run_engine

pytestmark = pytest.mark.django_db


def test_high_risk_creates_one_bilingual_draft(ward_a, point_a):
    rain(point_a, 60)
    assessment = run_engine()[(ward_a.pk, "FLOOD")]

    alert = assessment.alert
    assert alert.status == "DRAFT" and alert.created_by is None
    assert (alert.hazard, alert.severity, alert.source_type) == ("FLOOD", "HIGH", "AUTO_THRESHOLD")
    assert list(alert.wards.all()) == [ward_a]
    assert alert.expires_at == NOW + timedelta(hours=6)
    assert "modelled weather data" in alert.message_en and "DHM" in alert.message_en
    assert "DHM" in alert.message_ne and "बाढी" in alert.title_ne
    assert alert.instructions_en and alert.instructions_ne
    assert AuditLog.objects.filter(action="risk.draft_created").exists()
    assert AuditLog.objects.filter(action="alert.create", target_id=str(alert.pk)).exists()


def test_moderate_risk_creates_no_alert(ward_a, point_a):
    rain(point_a, 30)
    run_engine()
    assert not Alert.objects.exists()


def test_simulated_data_creates_a_simulated_alert(ward_a, point_a):
    rain(point_a, 80, source="SIMULATED")
    alert = run_engine()[(ward_a.pk, "LANDSLIDE")].alert
    assert alert.source_type == "SIMULATED" and alert.severity == "CRITICAL"
    assert alert.title_en.startswith("[SIMULATED]") and "SIMULATED" in alert.title_ne
    assert "NOT real rainfall" in alert.message_en


def test_nothing_is_ever_published_automatically(ward_a, point_a, django_capture_on_commit_callbacks):
    with mock.patch("apps.alerts.services.send_alert_push") as push:
        with django_capture_on_commit_callbacks(execute=True):
            rain(point_a, 60)
            run_engine()  # HIGH
            later = NOW + timedelta(hours=1)
            rain(point_a, 90, last_hour=later.replace(minute=0))
            run_engine(later)  # CRITICAL
    assert Alert.objects.exists()
    assert not Alert.objects.exclude(status__in=["DRAFT", "CANCELLED"]).exists()
    assert not AuditLog.objects.filter(action__in=["alert.approve", "alert.publish"]).exists()
    push.delay.assert_not_called()


def test_same_level_again_does_not_duplicate(ward_a, point_a):
    rain(point_a, 60)
    run_engine()
    second = run_engine(NOW + timedelta(minutes=15))[(ward_a.pk, "FLOOD")]

    assert Alert.objects.filter(hazard="FLOOD").count() == 1
    assert second.alert is None
    assert AuditLog.objects.filter(action="risk.draft_skipped").exists()


def test_open_alert_at_a_higher_level_blocks_a_new_draft(ward_a, point_a):
    # An authority already published a CRITICAL flood alert for the ward.
    official = alert_services.create_alert(None, alert_data(
        ward_a, source_type="ADMIN", severity="CRITICAL", expires_at=NOW + timedelta(hours=12)))
    alert_services.approve_alert(official, None)
    alert_services.publish_alert(official, None)

    rain(point_a, 60)
    assert run_engine()[(ward_a.pk, "FLOOD")].alert is None
    assert Alert.objects.filter(hazard="FLOOD").count() == 1


def test_a_lower_level_does_not_create_a_new_draft(ward_a, point_a):
    rain(point_a, 80)
    run_engine()  # CRITICAL
    later = NOW + timedelta(hours=1)
    rain(point_a, 55, last_hour=later.replace(minute=0))
    assert run_engine(later)[(ward_a.pk, "FLOOD")].level == "HIGH"
    assert Alert.objects.filter(hazard="FLOOD").count() == 1


def test_simulated_alerts_do_not_block_real_ones(ward_a, point_a):
    alert_services.create_alert(None, alert_data(
        ward_a, source_type="SIMULATED", severity="CRITICAL", expires_at=NOW + timedelta(hours=6)))
    rain(point_a, 60)
    alert = run_engine()[(ward_a.pk, "FLOOD")].alert
    assert alert is not None and alert.source_type == "AUTO_THRESHOLD"


def test_an_expired_draft_does_not_block(ward_a, point_a):
    rain(point_a, 60)
    first = run_engine()[(ward_a.pk, "FLOOD")].alert
    later = NOW + timedelta(hours=7)  # the first draft expired after 6 hours
    rain(point_a, 60, last_hour=later.replace(minute=0))
    second = run_engine(later)[(ward_a.pk, "FLOOD")].alert
    assert second is not None and second.pk != first.pk


def test_escalation_supersedes_and_cancels_the_old_draft(ward_a, point_a):
    rain(point_a, 60)
    high = run_engine()[(ward_a.pk, "FLOOD")].alert
    later = NOW + timedelta(hours=1)
    rain(point_a, 80, last_hour=later.replace(minute=0))
    critical = run_engine(later)[(ward_a.pk, "FLOOD")].alert

    high.refresh_from_db()
    assert critical.severity == "CRITICAL" and critical.status == "DRAFT"
    assert critical.supersedes == high
    assert high.status == "CANCELLED" and f"#{critical.pk}" in high.cancelled_reason


def test_escalation_keeps_a_published_alert_for_the_authority(ward_a, point_a):
    rain(point_a, 60)
    high = run_engine()[(ward_a.pk, "FLOOD")].alert
    alert_services.approve_alert(high, None)
    alert_services.publish_alert(high, None)

    later = NOW + timedelta(hours=1)
    rain(point_a, 80, last_hour=later.replace(minute=0))
    critical = run_engine(later)[(ward_a.pk, "FLOOD")].alert

    high.refresh_from_db()
    assert critical.supersedes == high and critical.status == "DRAFT"
    assert high.status == "PUBLISHED"  # only the authority cancels what people already received
