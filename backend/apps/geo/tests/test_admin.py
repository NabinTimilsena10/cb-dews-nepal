"""The admin pages for wards and centres open without errors and include a map."""
import pytest
from django.contrib.gis.geos import Point

from apps.accounts.models import User
from apps.geo.models import EvacuationCentre

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("model", ["ward", "evacuationcentre"])
def test_admin_pages_show_a_map(client, ward_a, model):
    centre = EvacuationCentre.objects.create(
        name_en="A", name_ne="A", location=Point(83.975, 28.205, srid=4326), capacity=10
    )
    admin = User.objects.create_superuser("9800000099", "Test-pass-4821", full_name="Admin")
    client.force_login(admin)

    assert client.get(f"/admin/geo/{model}/").status_code == 200
    pk = ward_a.pk if model == "ward" else centre.pk  # ids are not reset between tests
    change_page = client.get(f"/admin/geo/{model}/{pk}/change/")
    assert change_page.status_code == 200
    assert b"olwidget" in change_page.content or b"MapWidget" in change_page.content
