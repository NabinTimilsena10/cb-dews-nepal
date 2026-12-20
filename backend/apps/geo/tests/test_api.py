"""Tests for /api/wards/ and /api/evacuation-centres/."""
import pytest
from django.contrib.gis.geos import Point

from apps.audit.models import AuditLog
from apps.geo.models import EvacuationCentre

pytestmark = pytest.mark.django_db

NEW_CENTRE = {
    "type": "Feature",
    "geometry": {"type": "Point", "coordinates": [83.975, 28.205]},  # inside ward_a
    "properties": {
        "name_en": "New Centre", "name_ne": "नयाँ केन्द्र", "capacity": 80, "data_source": "SIMULATED",
    },
}


def locate(api, lat, lng):
    return api.get("/api/wards/locate/", {"lat": lat, "lng": lng})


# --- Wards ---

def test_ward_list_is_public_geojson(api, ward_a, ward_b):
    response = api.get("/api/wards/")

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 2
    assert data["features"][0]["geometry"]["type"] == "MultiPolygon"
    assert data["features"][0]["properties"]["data_source"] == "SIMULATED"


def test_locate_finds_the_right_ward(api, ward_a, ward_b):
    assert locate(api, 28.205, 83.975).json()["id"] == ward_a.id
    assert locate(api, 28.220, 83.990).json()["id"] == ward_b.id


def test_locate_returns_404_outside_all_wards(api, ward_a, ward_b):
    assert locate(api, 27.7172, 85.3240).status_code == 404  # Kathmandu


@pytest.mark.parametrize(
    "params",
    [{}, {"lat": 28.2}, {"lat": "abc", "lng": 83.9}, {"lat": 91, "lng": 83.9},
     {"lat": 28.2, "lng": -181}, {"lat": "nan", "lng": 83.9}, {"lat": 28.2, "lng": "inf"}],
)
def test_locate_rejects_bad_coordinates(api, params):
    assert api.get("/api/wards/locate/", params).status_code == 400


def test_wards_cannot_be_changed_through_the_api(api, login_as, ward_a):
    login_as("ADMIN")
    assert api.delete(f"/api/wards/{ward_a.id}/").status_code == 405


# --- Evacuation centres ---

def test_centre_list_is_public_and_filters_by_ward(api, ward_a, ward_b):
    for name, lng, lat in [("A", 83.975, 28.205), ("B", 83.990, 28.220)]:
        EvacuationCentre.objects.create(
            name_en=name, name_ne=name, location=Point(lng, lat, srid=4326), capacity=10
        )

    everything = api.get("/api/evacuation-centres/").json()
    only_b = api.get("/api/evacuation-centres/", {"ward": ward_b.id}).json()

    assert everything["type"] == "FeatureCollection"
    assert len(everything["features"]) == 2
    assert [f["properties"]["name_en"] for f in only_b["features"]] == ["B"]


def test_public_does_not_see_inactive_centres(api, ward_a):
    EvacuationCentre.objects.create(
        name_en="Closed", name_ne="बन्द", location=Point(83.975, 28.205, srid=4326),
        capacity=10, is_active=False,
    )
    assert api.get("/api/evacuation-centres/").json()["features"] == []


@pytest.mark.parametrize("role", ["CITIZEN", "COORDINATOR"])
def test_other_roles_cannot_create_centres(api, login_as, ward_a, role):
    login_as(role)
    assert api.post("/api/evacuation-centres/", NEW_CENTRE, format="json").status_code == 403
    assert not EvacuationCentre.objects.exists()


def test_visitors_cannot_create_centres(api, ward_a):
    assert api.post("/api/evacuation-centres/", NEW_CENTRE, format="json").status_code == 401


@pytest.mark.parametrize("role", ["AUTHORITY", "ADMIN"])
def test_authority_and_admin_can_create_centres(api, login_as, ward_a, ward_b, role):
    login_as(role)
    # A client-supplied ward is ignored: the ward comes from the location.
    body = NEW_CENTRE | {"properties": NEW_CENTRE["properties"] | {"ward": ward_b.id}}

    response = api.post("/api/evacuation-centres/", body, format="json")

    assert response.status_code == 201
    assert response.json()["properties"]["ward"] == ward_a.id


def test_authority_can_update_and_delete_centres(api, login_as, ward_a, ward_b):
    login_as("AUTHORITY")
    centre_id = api.post("/api/evacuation-centres/", NEW_CENTRE, format="json").json()["id"]
    url = f"/api/evacuation-centres/{centre_id}/"

    move = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [83.990, 28.220]}, "properties": {}}
    moved = api.patch(url, move, format="json")
    assert moved.status_code == 200
    assert moved.json()["properties"]["ward"] == ward_b.id

    assert api.delete(url).status_code == 204
    assert not EvacuationCentre.objects.exists()


def test_citizen_cannot_delete_centres(api, login_as, ward_a):
    centre = EvacuationCentre.objects.create(
        name_en="A", name_ne="A", location=Point(83.975, 28.205, srid=4326), capacity=10
    )
    login_as("CITIZEN")
    assert api.delete(f"/api/evacuation-centres/{centre.id}/").status_code == 403


# --- Verified (real) centres ---

def real_centre(**props):
    return {"type": "Feature", "geometry": NEW_CENTRE["geometry"],
            "properties": NEW_CENTRE["properties"] | {"data_source": "OFFICIAL"} | props}


def test_a_real_centre_needs_who_verified_it_and_when(api, login_as, ward_a):
    login_as("AUTHORITY")

    response = api.post("/api/evacuation-centres/", real_centre(), format="json")

    assert response.status_code == 400
    assert set(response.json()) == {"source_name", "verified_on"}
    assert not EvacuationCentre.objects.exists()


def test_a_verified_centre_is_saved_with_its_source_and_logged(api, login_as, ward_a):
    login_as("AUTHORITY")
    body = real_centre(source_name="Ward office (test)", verified_on="2026-12-19", source_url="https://example.org/list")

    response = api.post("/api/evacuation-centres/", body, format="json")

    assert response.status_code == 201
    props = response.json()["properties"]
    assert (props["source_name"], props["verified_on"], props["ward"]) == ("Ward office (test)", "2026-12-19", ward_a.id)
    assert AuditLog.objects.filter(action="evacuation_centre.create").count() == 1


def test_a_simulated_centre_cannot_become_real_without_a_source(api, login_as, ward_a):
    login_as("AUTHORITY")
    centre_id = api.post("/api/evacuation-centres/", NEW_CENTRE, format="json").json()["id"]
    change = {"type": "Feature", "properties": {"data_source": "OPEN_DATA"}}

    assert api.patch(f"/api/evacuation-centres/{centre_id}/", change, format="json").status_code == 400
    assert EvacuationCentre.objects.get().data_source == "SIMULATED"
