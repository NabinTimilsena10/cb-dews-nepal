"""Helpers for monitoring tests. Open-Meteo is never contacted: FakeOpenMeteo replaces
urlopen. All points, wards and rainfall values here are SIMULATED test data."""
import io
import json
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError

import pytest
from django.contrib.gis.geos import Point

from apps.monitoring.models import MonitoringPoint

NEPAL = timezone(timedelta(hours=5, minutes=45))
# A fixed "now" for the tests: 19 Dec 2026, 10:30 Nepal time.
NOW = datetime(2026, 12, 19, 10, 30, tzinfo=NEPAL)


def answer(values, first_hour="2026-12-19T08:00"):
    """An Open-Meteo answer with one hourly value per hour, starting at first_hour (local)."""
    start = datetime.fromisoformat(first_hour)
    return {
        "latitude": 28.2, "longitude": 83.97, "utc_offset_seconds": 20700, "timezone": "Asia/Kathmandu",
        "hourly_units": {"time": "iso8601", "precipitation": "mm"},
        "hourly": {
            "time": [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(len(values))],
            "precipitation": values,
        },
    }


def http_error(code, reason="Something is wrong"):
    body = io.BytesIO(json.dumps({"error": True, "reason": reason}).encode())
    return HTTPError("https://api.open-meteo.com/v1/forecast", code, "error", {}, body)


class FakeOpenMeteo:
    """Answers each request with the next item in .replies (a dict = JSON answer, an
    exception = raised, bytes = raw body). The last item is reused if the list runs out."""

    def __init__(self):
        self.replies = [answer([0.0, 1.5, 2.0, 0.5])]
        self.requests = []

    def urlopen(self, request, timeout):
        self.requests.append(request)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, dict):
            reply = json.dumps(reply).encode()
        return io.BytesIO(reply)


@pytest.fixture
def fake_open_meteo(monkeypatch):
    fake = FakeOpenMeteo()
    monkeypatch.setattr("apps.monitoring.openmeteo.urlopen", fake.urlopen)
    monkeypatch.setattr("apps.monitoring.openmeteo.sleep", lambda seconds: None)  # no real waiting
    return fake


@pytest.fixture
def point_a(ward_a):
    return MonitoringPoint.objects.create(name="Point A", location=Point(83.975, 28.205, srid=4326))


@pytest.fixture
def point_b(ward_b):
    return MonitoringPoint.objects.create(name="Point B", location=Point(83.990, 28.220, srid=4326))
