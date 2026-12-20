"""Tests for the create_monitoring_points and simulate_rain commands."""
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.audit.models import AuditLog
from apps.monitoring.models import MonitoringPoint, Reading
from apps.monitoring.services import save_readings

from .conftest import NOW

pytestmark = pytest.mark.django_db


def simulate(ward, mm, hours):
    call_command("simulate_rain", ward=ward.id, mm_per_hour=mm, hours=hours)


# --- create_monitoring_points ---

def test_creates_one_point_per_pilot_ward_inside_it(ward_a, ward_b):
    call_command("create_monitoring_points")
    call_command("create_monitoring_points")  # second run changes nothing

    points = MonitoringPoint.objects.order_by("name")
    assert [(p.name, p.ward) for p in points] == [("Test Ward 1 centre", ward_a), ("Test Ward 2 centre", ward_b)]


def test_test_wards_get_a_point_too(test_ward):
    call_command("create_monitoring_points")
    assert MonitoringPoint.objects.get().ward == test_ward


def test_pokhara_9_and_11_get_their_point_on_the_seti_river():
    call_command("load_wards", "data/pokhara_wards_9_11.geojson", stdout=StringIO())
    call_command("create_monitoring_points", stdout=StringIO())

    points = {p.ward.name_en: p for p in MonitoringPoint.objects.select_related("ward")}
    assert sorted(points) == ["Pokhara-11", "Pokhara-9"]
    assert points["Pokhara-9"].name == "Pokhara-9 Seti River at Ramghat"
    assert points["Pokhara-9"].location.coords == (83.99335, 28.21319)
    assert points["Pokhara-11"].location.coords == (83.99520, 28.21589)


# --- simulate_rain ---

def test_simulated_readings_are_marked_simulated(ward_a, point_a):
    simulate(ward_a, 40, 6)

    readings = Reading.objects.all()
    assert readings.count() == 6
    assert {r.source for r in readings} == {"SIMULATED"}
    assert {r.rainfall_mm for r in readings} == {40.0}
    assert not any(r.is_forecast for r in readings)
    assert "[SIMULATED]" in str(readings[0])
    assert AuditLog.objects.filter(action="monitoring.simulate_rain").exists()


def test_simulating_again_replaces_values(ward_a, point_a):
    simulate(ward_a, 40, 6)
    simulate(ward_a, 10, 6)

    assert Reading.objects.count() == 6
    assert {r.rainfall_mm for r in Reading.objects.all()} == {10.0}


def test_simulation_only_touches_the_chosen_ward(ward_a, point_a, point_b):
    simulate(ward_a, 40, 3)

    assert set(Reading.objects.values_list("point", flat=True)) == {point_a.id}


def test_clear_deletes_only_simulated_readings(ward_a, ward_b, point_a, point_b):
    save_readings(point_a, "MODELLED", [(NOW, 2.0)], NOW)
    simulate(ward_a, 40, 3)
    simulate(ward_b, 40, 3)

    call_command("simulate_rain", clear=True, ward=ward_a.id)
    assert Reading.objects.filter(source="SIMULATED").count() == 3  # ward B's are left

    call_command("simulate_rain", clear=True)
    assert list(Reading.objects.values_list("source", flat=True)) == ["MODELLED"]


@pytest.mark.parametrize(
    "options, message",
    [({"ward": 99999, "mm_per_hour": 5, "hours": 2}, "no ward with id"),
     ({"mm_per_hour": 5, "hours": 2}, "Give --ward"),
     ({"ward": "A", "mm_per_hour": -1, "hours": 2}, "between 0 and"),
     ({"ward": "A", "mm_per_hour": 5, "hours": 0}, "between 1 and")],
)
def test_bad_options_are_refused(ward_a, point_a, options, message):
    if options.get("ward") == "A":
        options["ward"] = ward_a.id
    with pytest.raises(CommandError, match=message):
        call_command("simulate_rain", **options)
    assert Reading.objects.count() == 0


def test_ward_without_point_is_refused(ward_a):
    with pytest.raises(CommandError, match="create_monitoring_points"):
        simulate(ward_a, 5, 2)
