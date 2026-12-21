"""Tests for downloading Open-Meteo rainfall (services.ingest_open_meteo and the client)."""
from datetime import datetime, timezone
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command

from apps.monitoring import tasks
from apps.monitoring.models import IngestionRun, MonitoringPoint, Reading
from apps.monitoring.services import ingest_open_meteo

from .conftest import NOW, answer, http_error

pytestmark = pytest.mark.django_db
Status = IngestionRun.Status


def test_readings_are_saved_with_times_and_forecast_flag(fake_open_meteo, point_a):
    run = ingest_open_meteo(now=NOW)  # NOW = 10:30; answer has hours ending 08:00..11:00

    assert run.status == Status.SUCCESS
    assert run.records_saved == 4
    assert run.finished_at is not None
    readings = list(Reading.objects.order_by("observed_at"))
    assert [r.rainfall_mm for r in readings] == [0.0, 1.5, 2.0, 0.5]
    assert {r.source for r in readings} == {"MODELLED"}
    # 08:00 Nepal time (UTC+5:45) is 02:15 UTC.
    assert readings[0].observed_at == datetime(2026, 12, 19, 2, 15, tzinfo=timezone.utc)
    # Hours ending 08:00, 09:00, 10:00 are past; 11:00 is still a forecast at 10:30.
    assert [r.is_forecast for r in readings] == [False, False, False, True]


def test_request_asks_for_the_right_data(fake_open_meteo, point_a):
    ingest_open_meteo(now=NOW)

    request = fake_open_meteo.requests[0]
    params = parse_qs(urlparse(request.full_url).query)
    assert request.full_url.startswith("https://api.open-meteo.com/v1/forecast?")
    assert params["hourly"] == ["precipitation"]
    assert params["timezone"] == ["Asia/Kathmandu"]
    assert params["past_hours"] == ["72"] and params["forecast_hours"] == ["24"]
    assert params["latitude"] == ["28.2050"] and params["longitude"] == ["83.9750"]
    assert request.get_header("User-agent").startswith("CB-DEWS-Nepal/")


def test_downloading_again_updates_instead_of_duplicating(fake_open_meteo, point_a):
    ingest_open_meteo(now=NOW)
    fake_open_meteo.replies = [answer([0.0, 1.5, 9.0, 0.5])]  # 10:00 value was revised

    ingest_open_meteo(now=NOW)

    assert Reading.objects.count() == 4
    assert Reading.objects.order_by("observed_at")[2].rainfall_mm == 9.0


def test_a_forecast_hour_that_has_passed_gets_its_own_past_reading(fake_open_meteo, point_a):
    ingest_open_meteo(now=NOW)  # 11:00 saved as a forecast
    ingest_open_meteo(now=NOW.replace(hour=11, minute=30))  # now 11:00 is in the past

    at_11 = Reading.objects.filter(observed_at=datetime(2026, 12, 19, 5, 15, tzinfo=timezone.utc))
    assert sorted(r.is_forecast for r in at_11) == [False, True]
    assert Reading.objects.count() == 5


def test_http_error_is_recorded_and_not_retried(fake_open_meteo, point_a):
    fake_open_meteo.replies = [http_error(400, "Parameter latitude is wrong")]

    run = ingest_open_meteo(now=NOW)

    assert run.status == Status.FAILED
    assert run.records_saved == 0
    assert "HTTP 400: Parameter latitude is wrong" in run.error
    assert len(fake_open_meteo.requests) == 1  # a 4xx error is not tried again
    assert Reading.objects.count() == 0


def test_temporary_errors_are_retried(fake_open_meteo, point_a):
    fake_open_meteo.replies = [URLError("timed out"), http_error(503), answer([1.0])]

    run = ingest_open_meteo(now=NOW)

    assert run.status == Status.SUCCESS
    assert len(fake_open_meteo.requests) == 3


def test_gives_up_after_three_tries(fake_open_meteo, point_a):
    fake_open_meteo.replies = [http_error(503, "Server busy") for _ in range(3)]

    run = ingest_open_meteo(now=NOW)

    assert run.status == Status.FAILED
    assert "gave up after 3 tries" in run.error and "Server busy" in run.error
    assert len(fake_open_meteo.requests) == 3


@pytest.mark.parametrize(
    "reply",
    [b"<html>not json</html>", {"error": True}, [answer([1.0])],
     {**answer([1.0]), "hourly_units": {"precipitation": "inch"}},
     {**answer([1.0, 2.0]), "hourly": {"time": ["2026-12-19T08:00"], "precipitation": [1.0, 2.0]}},
     {**answer([1.0]), "hourly": {"time": ["yesterday"], "precipitation": [1.0]}}],
    ids=["not-json", "no-data", "list", "wrong-unit", "length-mismatch", "bad-time"],
)
def test_bad_answers_are_recorded_not_raised(fake_open_meteo, point_a, reply):
    fake_open_meteo.replies = [reply]

    run = ingest_open_meteo(now=NOW)

    assert run.status == Status.FAILED
    assert run.error.startswith("Point A: ")
    assert Reading.objects.count() == 0


def test_impossible_values_are_skipped(fake_open_meteo, point_a):
    fake_open_meteo.replies = [answer([1.0, None, -2.0, 9999, "3", True, 2.5])]

    run = ingest_open_meteo(now=NOW)

    assert run.status == Status.PARTIAL
    assert run.records_saved == 2
    assert "skipped 5" in run.error
    assert sorted(Reading.objects.values_list("rainfall_mm", flat=True)) == [1.0, 2.5]


def test_one_failing_point_gives_partial(fake_open_meteo, point_a, point_b):
    fake_open_meteo.replies = [answer([1.0, 2.0]), http_error(400, "bad")]

    run = ingest_open_meteo(now=NOW)

    assert run.status == Status.PARTIAL
    assert run.records_saved == 2
    assert "Point B: HTTP 400" in run.error
    assert set(Reading.objects.values_list("point__name", flat=True)) == {"Point A"}


def test_inactive_points_are_skipped_and_no_points_fails(fake_open_meteo, point_a):
    point_a.is_active = False
    point_a.save()

    run = ingest_open_meteo(now=NOW)

    assert run.status == Status.FAILED
    assert "No active monitoring points" in run.error
    assert fake_open_meteo.requests == []


def test_only_pilot_ward_points_are_downloaded(fake_open_meteo, point_a, test_ward):
    """The hidden TEST wards (Demo Ward A/B) and points outside every ward get no Open-Meteo
    data; they can still be given SIMULATED rain, and the engine still assesses them."""
    in_test_ward = MonitoringPoint.objects.create(name="Test point", location=Point(83.955, 28.205, srid=4326))
    outside = MonitoringPoint.objects.create(name="Outside", location=Point(84.5, 28.7, srid=4326))
    assert (in_test_ward.ward, outside.ward) == (test_ward, None)

    run = ingest_open_meteo(now=NOW)

    assert run.status == Status.SUCCESS
    assert len(fake_open_meteo.requests) == 1  # only Point A (pilot ward 1)
    assert set(Reading.objects.values_list("point__name", flat=True)) == {"Point A"}

    call_command("simulate_rain", ward=test_ward.pk, mm_per_hour=10, hours=1)
    assert Reading.objects.filter(point=in_test_ward, source="SIMULATED").count() == 1


def test_unexpected_errors_do_not_crash_the_task(monkeypatch, point_a):
    def explode(lat, lng):
        raise RuntimeError("boom")

    monkeypatch.setattr("apps.monitoring.openmeteo.fetch_hourly_precipitation", explode)

    result = tasks.ingest_open_meteo()  # runs the task directly, without a worker

    run = IngestionRun.objects.get()
    assert result.startswith("FAILED")
    assert "RuntimeError('boom')" in run.error


def test_point_ward_is_set_from_location(point_a, point_b, ward_a, ward_b):
    assert point_a.ward == ward_a
    assert point_b.ward == ward_b
