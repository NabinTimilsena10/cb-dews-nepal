"""Helpers for risk tests. All rainfall here is made-up test data.

The seeded default thresholds (migration 0002) are in the test database:
RAIN_1H 25 / 50 / 75 mm for FLOOD and LANDSLIDE, and inactive LANDSLIDE RAIN_24H / RAIN_72H.
"""
from datetime import datetime, timedelta, timezone

import pytest
from django.contrib.gis.geos import Point

from apps.monitoring.models import MonitoringPoint, Reading
from apps.risk import engine

NEPAL = timezone(timedelta(hours=5, minutes=45))
# "Now" for the tests: half past the current hour, Nepal time; the latest full hour ends on the hour.
# It follows the real clock (fixed once per test run) because the alert services compare expiry
# times with the real time: a fixed date in the past made automatic drafts "already expired".
LAST_HOUR = datetime.now(NEPAL).replace(minute=0, second=0, microsecond=0)
NOW = LAST_HOUR + timedelta(minutes=30)


def rain(point, mm, hours=1, source="MODELLED", last_hour=LAST_HOUR, forecast=False):
    """Save `hours` hourly readings of `mm` each, the last one ending at last_hour
    (for a forecast: the first one ending one hour after last_hour)."""
    for i in range(hours):
        when = last_hour + timedelta(hours=i + 1) if forecast else last_hour - timedelta(hours=i)
        Reading.objects.create(point=point, source=source, observed_at=when, rainfall_mm=mm, is_forecast=forecast)


def run_engine(now=NOW):
    """Run the engine; returns {(ward id, hazard): assessment}."""
    return {(a.ward_id, a.hazard): a for a in engine.run(now=now)}


@pytest.fixture
def point_a(ward_a):
    return MonitoringPoint.objects.create(name="Point A", location=Point(83.975, 28.205, srid=4326))


@pytest.fixture
def point_a2(ward_a):
    return MonitoringPoint.objects.create(name="Point A2", location=Point(83.972, 28.202, srid=4326))


@pytest.fixture
def point_b(ward_b):
    return MonitoringPoint.objects.create(name="Point B", location=Point(83.990, 28.220, srid=4326))
