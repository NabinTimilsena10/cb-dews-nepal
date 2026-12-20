"""The load_wards and load_evacuation_centres commands with the demo files and the real
Pokhara ward file."""
import json
from io import StringIO

import pytest
from django.contrib.gis.geos import Point
from django.core.management import CommandError, call_command

from apps.geo.models import EvacuationCentre, Ward

pytestmark = pytest.mark.django_db

REAL_WARDS = "data/pokhara_wards_9_11.geojson"


def load_demo():
    call_command("load_wards", stdout=StringIO())
    call_command("load_evacuation_centres", stdout=StringIO())


def test_demo_files_load_as_simulated_test_wards():
    load_demo()

    assert sorted(Ward.objects.values_list("name_en", flat=True)) == ["Demo Ward A", "Demo Ward B"]
    assert set(Ward.objects.values_list("data_source", "is_test", "is_pilot")) == {("SIMULATED", True, False)}
    assert set(EvacuationCentre.objects.values_list("data_source", flat=True)) == {"SIMULATED"}
    for centre in EvacuationCentre.objects.all():
        assert centre.ward is not None  # each demo centre lies inside a demo ward


def test_pokhara_wards_load_as_open_data_pilot_wards_with_their_source():
    call_command("load_wards", REAL_WARDS, stdout=StringIO())

    wards = {w.ward_number: w for w in Ward.objects.all()}
    assert sorted(wards) == [9, 11]
    nine = wards[9]
    assert (nine.name_en, nine.name_ne, nine.municipality) == ("Pokhara-9", "पोखरा-९", "Pokhara Metropolitan City")
    assert wards[11].name_ne == "पोखरा-११"
    for ward in wards.values():
        assert ward.is_pilot and not ward.is_test
        assert ward.data_source == "OPEN_DATA"
        assert ward.source_name == "OpenStreetMap"
        assert ward.source_url.startswith("https://www.openstreetmap.org/relation/")
        assert "OpenStreetMap contributors" in ward.licence
    # Ramghat lies on the border: Ramghat Park in ward 9, the riverside crematorium in ward 11.
    assert Ward.containing(Point(83.9921665, 28.2186230, srid=4326)) == nine
    assert Ward.containing(Point(83.9945013, 28.2125666, srid=4326)) == wards[11]


def test_real_and_test_wards_load_together_without_overlap():
    load_demo()
    call_command("load_wards", REAL_WARDS, stdout=StringIO())
    assert Ward.objects.public().count() == 2 and Ward.objects.filter(is_test=True).count() == 2


def feature(**props):
    base = {"name_en": "X", "name_ne": "X", "ward_number": 1, "municipality": "M", "is_pilot": True,
            "data_source": "OPEN_DATA", "source_name": "S", "source_url": "https://example.org", "licence": "L"}
    base.update(props)
    return {"type": "Feature", "properties": base, "geometry": {
        "type": "Polygon", "coordinates": [[[83.98, 28.21], [83.99, 28.21], [83.99, 28.22], [83.98, 28.22], [83.98, 28.21]]]}}


def write(tmp_path, *features):
    path = tmp_path / "wards.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": list(features)}))
    return str(path)


def test_a_real_boundary_without_its_source_is_refused(tmp_path):
    with pytest.raises(CommandError, match="source_url"):
        call_command("load_wards", write(tmp_path, feature(source_url="")), stdout=StringIO())
    assert not Ward.objects.exists()


def test_a_test_ward_overlapping_a_real_ward_is_refused(tmp_path):
    real = feature()
    test = feature(name_en="T", ward_number=2, is_pilot=False, is_test=True, data_source="SIMULATED")
    with pytest.raises(CommandError, match="overlaps real ward"):
        call_command("load_wards", write(tmp_path, real, test), stdout=StringIO())
    assert not Ward.objects.exists()


def test_loading_twice_does_not_duplicate():
    load_demo()
    load_demo()
    assert Ward.objects.count() == 2
    assert EvacuationCentre.objects.count() == 2


def test_bad_file_saves_nothing(tmp_path):
    bad = tmp_path / "bad.geojson"
    bad.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"name_en": "X"},
         "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}},
    ]}))
    with pytest.raises(CommandError, match="missing properties"):
        call_command("load_wards", str(bad))
    assert not Ward.objects.exists()
