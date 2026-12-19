"""Tests for the risk engine: metrics, levels, thresholds and data sources."""
from datetime import timedelta

import pytest

from apps.audit.models import AuditLog
from apps.risk.models import Threshold

from .conftest import LAST_HOUR, NOW, rain, run_engine

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "mm, level",
    [(0, "LOW"), (24.9, "LOW"), (25, "MODERATE"), (49.9, "MODERATE"), (50, "HIGH"),
     (74.9, "HIGH"), (75, "CRITICAL"), (120, "CRITICAL")],
)
def test_level_boundaries_use_the_lower_bound(point_a, ward_a, mm, level):
    rain(point_a, mm)
    results = run_engine()
    assert results[(ward_a.pk, "FLOOD")].level == level
    assert results[(ward_a.pk, "LANDSLIDE")].level == level


def test_no_readings_gives_unknown_never_low(ward_a, point_a):
    results = run_engine()
    for hazard in ("FLOOD", "LANDSLIDE"):
        assessment = results[(ward_a.pk, hazard)]
        assert assessment.level == "UNKNOWN"
        assert assessment.metrics == {} and assessment.triggered_by == [] and assessment.data_until is None


def test_old_readings_give_unknown(ward_a, point_a):
    rain(point_a, 80, last_hour=NOW - timedelta(hours=3))
    assert run_engine()[(ward_a.pk, "FLOOD")].level == "UNKNOWN"


def test_forecast_alone_gives_unknown(ward_a, point_a):
    rain(point_a, 80, hours=3, forecast=True)
    assert run_engine()[(ward_a.pk, "FLOOD")].level == "UNKNOWN"


def test_metrics_sum_the_right_hours(ward_a, point_a):
    rain(point_a, 1, hours=80)  # 1 mm in each of the last 80 hours
    rain(point_a, 2, hours=8, forecast=True)  # 2 mm in each of the next 8 hours

    metrics = run_engine()[(ward_a.pk, "FLOOD")].metrics["MODELLED"]
    assert metrics == {"RAIN_1H": 1, "RAIN_3H": 3, "RAIN_24H": 24, "RAIN_72H": 72, "RAIN_NEXT_6H": 12}


def test_highest_point_in_the_ward_counts(ward_a, point_a, point_a2):
    rain(point_a, 10)
    rain(point_a2, 55)
    assessment = run_engine()[(ward_a.pk, "FLOOD")]
    assert assessment.level == "HIGH"
    assert assessment.metrics["MODELLED"]["RAIN_1H"] == 55


def test_triggered_by_explains_the_level(ward_a, point_a):
    rain(point_a, 60)
    assessment = run_engine()[(ward_a.pk, "FLOOD")]
    [trigger] = assessment.triggered_by
    assert trigger["metric"] == "RAIN_1H" and trigger["value"] == 60 and trigger["threshold"] == 50
    assert trigger["level"] == "HIGH" and trigger["data_source"] == "MODELLED"
    assert assessment.data_until == LAST_HOUR


def test_inactive_thresholds_are_ignored(ward_a, point_a):
    # The seeded LANDSLIDE RAIN_72H rule is inactive: 72 hours of 10 mm (720 mm) is ignored.
    rain(point_a, 10, hours=72)
    assert run_engine()[(ward_a.pk, "LANDSLIDE")].level == "LOW"

    Threshold.objects.filter(hazard="LANDSLIDE", metric="RAIN_72H").update(is_active=True)
    assert run_engine()[(ward_a.pk, "LANDSLIDE")].level == "CRITICAL"


def test_with_only_inactive_thresholds_the_level_is_unknown(ward_a, point_a):
    Threshold.objects.filter(hazard="FLOOD").update(is_active=False)
    rain(point_a, 80)
    assert run_engine()[(ward_a.pk, "FLOOD")].level == "UNKNOWN"


def test_a_wards_own_threshold_replaces_the_default(ward_a, ward_b, point_a, point_b):
    Threshold.objects.create(ward=ward_a, hazard="FLOOD", metric="RAIN_1H", moderate_mm=5, high_mm=10, critical_mm=15)
    rain(point_a, 10)
    rain(point_b, 10)
    results = run_engine()
    assert results[(ward_a.pk, "FLOOD")].level == "HIGH"  # own threshold
    assert results[(ward_b.pk, "FLOOD")].level == "LOW"  # default 25 / 50 / 75


def test_forecast_threshold(ward_a, point_a):
    Threshold.objects.create(hazard="FLOOD", metric="RAIN_NEXT_6H", moderate_mm=20, high_mm=40, critical_mm=80)
    rain(point_a, 0)
    rain(point_a, 10, hours=6, forecast=True)  # 60 mm expected
    assert run_engine()[(ward_a.pk, "FLOOD")].level == "HIGH"


def test_simulated_data_makes_a_simulated_assessment(ward_a, point_a):
    rain(point_a, 0)  # real modelled data says LOW
    rain(point_a, 60, source="SIMULATED")
    assessment = run_engine()[(ward_a.pk, "FLOOD")]
    assert assessment.level == "HIGH" and assessment.data_source == "SIMULATED"
    assert assessment.triggered_by[0]["data_source"] == "SIMULATED"
    assert set(assessment.metrics) == {"MODELLED", "SIMULATED"}  # both are kept for checking


def test_real_data_wins_a_tie_with_simulated_data(ward_a, point_a):
    rain(point_a, 60)
    rain(point_a, 55, source="SIMULATED")
    assessment = run_engine()[(ward_a.pk, "FLOOD")]
    assert assessment.level == "HIGH" and assessment.data_source == "MODELLED"


def test_only_pilot_wards_are_assessed(ward_a, ward_b, point_a):
    ward_b.is_pilot = False
    ward_b.save()
    assert {ward for ward, _hazard in run_engine()} == {ward_a.pk}


def test_each_run_is_audit_logged(ward_a, point_a):
    rain(point_a, 30)
    run_engine()
    log = AuditLog.objects.get(action="risk.engine_run")
    assert "Test Ward 1 FLOOD: MODERATE (MODELLED)" in log.details["results"]


def test_a_failing_ward_does_not_stop_the_others(monkeypatch, ward_a, ward_b, point_a, point_b):
    from apps.risk import engine

    real = engine.ward_metrics

    def broken_for_a(ward, now):
        if ward.pk == ward_a.pk:
            raise RuntimeError("boom")
        return real(ward, now)

    monkeypatch.setattr(engine, "ward_metrics", broken_for_a)
    rain(point_b, 30)
    results = run_engine()
    assert set(results) == {(ward_b.pk, "FLOOD"), (ward_b.pk, "LANDSLIDE")}
    assert AuditLog.objects.get(action="risk.engine_run").details["errors"]
