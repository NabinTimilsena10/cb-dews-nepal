"""Helpers for report tests. Every person, place and photo here is made up (SIMULATED)."""
import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.models import User
from apps.reports import services
from apps.reports.demo import demo_photo

# Inside "Test Ward 1" (ward_a in the root conftest.py): longitude 83.970-83.980, latitude 28.200-28.210.
INSIDE = {"latitude": 28.205, "longitude": 83.975}
OUTSIDE = {"latitude": 28.300, "longitude": 84.100}
METRES_PER_DEGREE_LAT = 111_195  # near enough at this latitude


def north_of(place, metres):
    return {**place, "latitude": place["latitude"] + metres / METRES_PER_DEGREE_LAT}


def upload(data=None, name="photo.jpg", content_type="image/jpeg"):
    return SimpleUploadedFile(name, data if data is not None else demo_photo(), content_type=content_type)


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    cache.clear()  # rate-limit counters live in the cache
    yield
    cache.clear()


@pytest.fixture
def citizen(db):
    return User.objects.create_user("9833333333", "Test-pass-4821", full_name="Citizen One", role="CITIZEN")


@pytest.fixture
def other_citizen(db):
    return User.objects.create_user("9844444444", "Test-pass-4821", full_name="Citizen Two", role="CITIZEN")


@pytest.fixture
def officer(db):
    return User.objects.create_user("9811111111", "Test-pass-4821", full_name="Officer One", role="AUTHORITY")


@pytest.fixture
def make_report(citizen, ward_a):
    """make_report(status="VERIFIED", hazard_type="LANDSLIDE", place=OUTSIDE, ...) -> a report
    already moved to that status by an officer."""
    officer = User.objects.create_user("9855555555", "Test-pass-4821", full_name="Reviewer", role="AUTHORITY")

    def _make(status="SUBMITTED", place=INSIDE, photos=(), reporter=None, duplicate_of=None, **fields):
        data = {"hazard_type": "FLOOD", "description": "Water over the road (test).", **place, **fields}
        report = services.submit_report(reporter or citizen, data, photos)
        if status != "SUBMITTED":
            report = services.start_review(report, officer)
        if status == "VERIFIED":
            report = services.verify_report(report, officer, "Checked (test).")
        elif status == "REJECTED":
            report = services.reject_report(report, officer, "Not a hazard (test).")
        elif status == "DUPLICATE":
            report = services.mark_duplicate(report, officer, "Same flood (test).", duplicate_of)
        return report

    return _make
