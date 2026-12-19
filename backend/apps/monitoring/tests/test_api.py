"""Tests for /api/monitoring/points/ and /api/monitoring/readings/."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.monitoring.models import IngestionRun, Reading

pytestmark = pytest.mark.django_db


def reading(point, hours_from_now, mm, source="MODELLED", is_forecast=False):
    return Reading.objects.create(
        point=point, source=source, rainfall_mm=mm, is_forecast=is_forecast,
        observed_at=timezone.now() + timedelta(hours=hours_from_now),
    )


def test_points_are_public_geojson_with_attribution(api, point_a, point_b):
    point_b.is_active = False
    point_b.save()
    IngestionRun.objects.create(source="MODELLED", status="SUCCESS", finished_at=timezone.now())

    data = api.get("/api/monitoring/points/").json()

    assert data["type"] == "FeatureCollection"
    assert [f["properties"]["name"] for f in data["features"]] == ["Point A"]
    assert data["features"][0]["geometry"]["type"] == "Point"
    assert data["features"][0]["properties"]["ward"] == point_a.ward_id
    assert data["attribution"]["text"] == "Weather data by Open-Meteo.com"
    assert data["last_updated"] is not None


def test_readings_filter_by_point_and_hours(api, point_a, point_b):
    reading(point_a, -1, 1.0)
    reading(point_a, -5, 5.0)
    reading(point_a, -30, 30.0)  # older than 24 hours
    reading(point_b, -1, 99.0)  # another point
    reading(point_a, -2, 40.0, source="SIMULATED")

    last_24 = api.get("/api/monitoring/readings/", {"point": point_a.id}).json()
    last_3 = api.get("/api/monitoring/readings/", {"point": point_a.id, "hours": 3}).json()

    assert [r["rainfall_mm"] for r in last_24["readings"]] == [5.0, 40.0, 1.0]
    assert [r["rainfall_mm"] for r in last_3["readings"]] == [40.0, 1.0]
    assert [r["source"] for r in last_3["readings"]] == ["SIMULATED", "MODELLED"]
    assert last_3["hours"] == 3
    assert last_3["attribution"]["licence"] == "CC BY 4.0"


def test_readings_include_future_forecast_but_not_old_forecasts(api, point_a):
    reading(point_a, -1, 1.0)
    reading(point_a, -1, 7.0, is_forecast=True)  # old forecast, replaced by the past value
    reading(point_a, 2, 3.0, is_forecast=True)

    data = api.get("/api/monitoring/readings/", {"point": point_a.id}).json()

    assert [(r["rainfall_mm"], r["is_forecast"]) for r in data["readings"]] == [(1.0, False), (3.0, True)]


@pytest.mark.parametrize(
    "params",
    [{}, {"point": 99999}, {"point": "abc"},
     {"point": "A", "hours": 0}, {"point": "A", "hours": 169}, {"point": "A", "hours": "x"}],
)
def test_readings_reject_bad_parameters(api, point_a, params):
    if params.get("point") == "A":
        params["point"] = point_a.id
    assert api.get("/api/monitoring/readings/", params).status_code == 400


def test_monitoring_api_is_read_only(api, login_as, point_a):
    login_as("ADMIN")
    assert api.post("/api/monitoring/points/", {}).status_code == 405
    assert api.post("/api/monitoring/readings/", {}).status_code == 405
