"""The load_wards and load_evacuation_centres commands with the demo files."""
import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.geo.models import EvacuationCentre, Ward

pytestmark = pytest.mark.django_db


def load_demo():
    call_command("load_wards", stdout=StringIO())
    call_command("load_evacuation_centres", stdout=StringIO())


def test_demo_files_load_as_simulated_data():
    load_demo()

    assert sorted(Ward.objects.values_list("name_en", flat=True)) == ["Demo Ward A", "Demo Ward B"]
    assert set(Ward.objects.values_list("data_source", flat=True)) == {"SIMULATED"}
    assert set(EvacuationCentre.objects.values_list("data_source", flat=True)) == {"SIMULATED"}
    for centre in EvacuationCentre.objects.all():
        assert centre.ward is not None  # each demo centre lies inside a demo ward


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
