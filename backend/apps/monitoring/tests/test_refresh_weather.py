"""Tests for the refresh_weather command (used by scripts/demo-start.ps1).
Open-Meteo is never contacted: fake_open_meteo answers. All data here is SIMULATED test data."""
from datetime import timedelta
from io import StringIO
from urllib.error import URLError

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.monitoring.models import IngestionRun, Reading
from apps.risk.models import RiskAssessment

from .conftest import NEPAL, answer

pytestmark = pytest.mark.django_db


def recent_answer(values):
    """An answer whose hours end just before now (Nepal time), so the engine sees fresh data."""
    first = timezone.now().astimezone(NEPAL).replace(minute=0, second=0, microsecond=0) - timedelta(hours=len(values) - 1)
    return answer(values, first_hour=first.strftime("%Y-%m-%dT%H:%M"))


def refresh():
    """The command's output, with runs of spaces made single (the columns are padded)."""
    out = StringIO()
    call_command("refresh_weather", stdout=out)
    return " ".join(out.getvalue().split())


def test_downloads_now_then_assesses_and_prints_the_levels(fake_open_meteo, point_a, test_ward):
    fake_open_meteo.replies = [recent_answer([0.0, 1.0, 0.5])]

    output = refresh()

    run = IngestionRun.objects.get()
    assert run.status == IngestionRun.Status.SUCCESS
    assert Reading.objects.count() == 3
    assert "Weather download: OK, 3 readings saved" in output
    # The engine ran in this process (no Celery needed): fresh data, so LOW, not UNKNOWN.
    levels = {(a.ward.name_en, a.hazard): a.level for a in RiskAssessment.objects.select_related("ward")}
    assert levels[("Test Ward 1", "FLOOD")] == "LOW"
    assert levels[("Test Ward 1", "LANDSLIDE")] == "LOW"
    assert "Test Ward 1 FLOOD LOW" in output
    assert "Test Ward 3" not in output  # hidden TEST wards are assessed but not printed


def test_heavy_rain_shows_the_level_and_the_draft_it_made(fake_open_meteo, point_a):
    fake_open_meteo.replies = [recent_answer([0.0, 0.0, 60.0])]  # 60 mm in the last hour: HIGH

    output = refresh()

    assert "Test Ward 1 FLOOD HIGH" in output
    assert "-> DRAFT alert #" in output


def test_a_failed_download_says_why_and_still_assesses(fake_open_meteo, point_a, point_b):
    fake_open_meteo.replies = [URLError("Temporary failure in name resolution")]

    with pytest.raises(CommandError, match="Could not download weather data from Open-Meteo") as error:
        refresh()

    message = str(error.value)
    assert "internet" in message
    assert message.count("name resolution") == 1  # one reason, not one per point
    assert "(and 1 more)" in message
    assert "UNKNOWN once it is more than 2 hours old" in message
    assert IngestionRun.objects.get().status == IngestionRun.Status.FAILED
    # The engine still ran: with no data the levels are UNKNOWN, never an old level.
    assert set(RiskAssessment.objects.values_list("level", flat=True)) == {"UNKNOWN"}
