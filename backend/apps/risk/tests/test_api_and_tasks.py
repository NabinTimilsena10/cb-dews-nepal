"""Tests for the public risk API and for queuing the engine after new data."""
from datetime import timedelta
from unittest import mock

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.monitoring import tasks as monitoring_tasks
from apps.monitoring.models import Reading

from .conftest import rain, run_engine

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    from rest_framework.test import APIClient

    return APIClient()  # not logged in: the risk API is public


def recent():
    """A "now" a few minutes after the latest full hour, so readings count as fresh."""
    now = timezone.now()
    return now, now.replace(minute=0, second=0, microsecond=0)


def test_current_gives_the_latest_level_per_ward_and_hazard(client, ward_a, ward_b, point_a):
    now, last_hour = recent()
    rain(point_a, 30, last_hour=last_hour)
    run_engine(now - timedelta(minutes=1))  # MODERATE
    Reading.objects.update(rainfall_mm=60)  # the same hour, downloaded again with more rain
    run_engine(now)  # HIGH: the newer assessment is the one shown

    response = client.get("/api/risk/current/")
    assert response.status_code == 200
    rows = {(r["ward"], r["hazard"]): r for r in response.json()["results"]}
    assert rows[(ward_a.pk, "FLOOD")]["level"] == "HIGH"
    assert rows[(ward_a.pk, "FLOOD")]["triggered_by"][0]["value"] == 60
    assert rows[(ward_b.pk, "FLOOD")]["level"] == "UNKNOWN"  # assessed, but no point / data
    assert "last_updated" in response.json() and "DHM" in response.json()["note"]
    assert "alert" not in rows[(ward_a.pk, "FLOOD")]  # draft alerts are not public


def test_current_lists_never_assessed_wards_as_unknown(client, ward_a):
    rows = client.get("/api/risk/current/").json()["results"]
    assert [(r["hazard"], r["level"], r["assessed_at"]) for r in rows] == [
        ("FLOOD", "UNKNOWN", None), ("LANDSLIDE", "UNKNOWN", None)]


def test_history_for_one_ward_and_period(client, ward_a, ward_b, point_a):
    now, last_hour = recent()
    rain(point_a, 30, last_hour=last_hour)
    run_engine(now - timedelta(hours=30))  # outside the default 24 hours
    run_engine(now - timedelta(minutes=5))

    data = client.get(f"/api/risk/history/?ward={ward_a.pk}").json()
    assert data["hours"] == 24
    assert len(data["results"]) == 2  # FLOOD and LANDSLIDE of the recent run only
    assert {r["ward"] for r in data["results"]} == {ward_a.pk}
    assert len(client.get(f"/api/risk/history/?ward={ward_a.pk}&hours=48").json()["results"]) == 4


@pytest.mark.parametrize("query", ["", "?ward=9999", "?ward={ward}&hours=0", "?ward={ward}&hours=500"])
def test_history_rejects_bad_queries(client, ward_a, query):
    assert client.get("/api/risk/history/" + query.format(ward=ward_a.pk)).status_code == 400


def test_simulate_rain_queues_the_engine(ward_a, point_a, django_capture_on_commit_callbacks):
    with mock.patch("apps.risk.tasks.run_risk_engine") as task:
        with django_capture_on_commit_callbacks(execute=True):
            call_command("simulate_rain", ward=ward_a.pk, mm_per_hour=40, hours=2)
            call_command("simulate_rain", clear=True)
    assert task.delay.call_count == 2


def test_ingestion_task_queues_the_engine(monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr("apps.monitoring.services.ingest_open_meteo",
                        lambda: mock.Mock(status="FAILED", records_saved=0))
    with mock.patch("apps.risk.tasks.run_risk_engine") as task:
        with django_capture_on_commit_callbacks(execute=True):
            monitoring_tasks.ingest_open_meteo()
    task.delay.assert_called_once_with()


def test_the_task_runs_the_engine(ward_a, point_a):
    from apps.risk.tasks import run_risk_engine

    result = run_risk_engine.apply().get()  # in this process, without a worker
    assert "Test Ward 1 FLOOD UNKNOWN" in result
