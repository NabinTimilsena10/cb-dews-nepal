"""Test data shared by every app's tests. All wards and phone numbers here are made up (SIMULATED)."""
import pytest
from django.contrib.gis.geos import MultiPolygon, Polygon
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.geo.models import DataSource, Ward


def make_ward(number, xmin, ymin, xmax, ymax, is_test=False):
    """A rectangular SIMULATED ward: a pilot ward, or with is_test=True a test ward (hidden from
    the public). Coordinates are (longitude, latitude)."""
    box = Polygon.from_bbox((xmin, ymin, xmax, ymax))
    return Ward.objects.create(
        name_en=f"Test Ward {number}",
        name_ne=f"परीक्षण वडा {number}",
        ward_number=number,
        municipality="Test Municipality",
        boundary=MultiPolygon(box, srid=4326),
        is_pilot=not is_test,
        is_test=is_test,
        data_source=DataSource.SIMULATED,
    )


@pytest.fixture(autouse=True)
def _media_in_temp_folder(settings, tmp_path):
    """Uploaded files (report photos) go to a temporary folder, never the real media volume."""
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def ward_a(db):
    return make_ward(1, 83.970, 28.200, 83.980, 28.210)


@pytest.fixture
def ward_b(db):
    return make_ward(2, 83.985, 28.215, 83.995, 28.225)


@pytest.fixture
def test_ward(db):
    """A TEST ward (like Demo Ward A/B), west of ward_a: hidden unless ?include_test=true."""
    return make_ward(3, 83.950, 28.200, 83.960, 28.210, is_test=True)


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def login_as(db, api):
    """login_as("AUTHORITY") makes the api client act as a user with that role."""

    def _login(role):
        user = User.objects.create_user(
            f"98000000{User.Role.values.index(role):02d}", "Test-pass-4821", full_name=role, role=role
        )
        api.force_authenticate(user)
        return user

    return _login
