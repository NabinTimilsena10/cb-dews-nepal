"""The ward of an evacuation centre is worked out from its location."""
import pytest
from django.contrib.gis.geos import Point

from apps.geo.models import EvacuationCentre

pytestmark = pytest.mark.django_db


def make_centre(lng, lat):
    return EvacuationCentre.objects.create(
        name_en="Test Centre", name_ne="परीक्षण केन्द्र", location=Point(lng, lat, srid=4326),
        capacity=50, data_source="SIMULATED",
    )


def test_ward_is_set_from_location(ward_a, ward_b):
    assert make_centre(83.975, 28.205).ward == ward_a
    assert make_centre(83.990, 28.220).ward == ward_b


def test_ward_follows_the_centre_when_it_moves(ward_a, ward_b):
    centre = make_centre(83.975, 28.205)

    centre.location = Point(83.990, 28.220, srid=4326)
    centre.save()

    assert centre.ward == ward_b


def test_centre_outside_every_ward_has_no_ward(ward_a):
    assert make_centre(85.3240, 27.7172).ward is None  # Kathmandu
