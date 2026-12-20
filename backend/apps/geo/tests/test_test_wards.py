"""TEST wards (like Demo Ward A and B) are hidden from the public everywhere, unless a request
asks with ?include_test=true; a real place is never put in a test ward; the risk engine,
simulated reports and monitoring points still use them. All data is SIMULATED."""
import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.alerts import services as alert_services
from apps.alerts.tests.conftest import alert_data
from apps.geo.models import EvacuationCentre, Ward
from apps.monitoring.models import MonitoringPoint
from apps.reports import services as report_services
from apps.risk import engine

pytestmark = pytest.mark.django_db

IN_WARD_A = (83.975, 28.205)  # (lng, lat)
IN_TEST_WARD = (83.955, 28.205)


def names(features):
    return sorted(f["properties"]["name_en"] for f in features)


def centre_at(lng, lat, name):
    return EvacuationCentre.objects.create(
        name_en=name, name_ne=name, location=Point(lng, lat, srid=4326), capacity=10, data_source="SIMULATED"
    )


@pytest.fixture
def officer(db):
    return User.objects.create_user("9811111111", "Test-pass-4821", full_name="Officer", role="AUTHORITY")


def published_alert(officer, wards):
    alert = alert_services.create_alert(officer, alert_data(wards[0], wards=wards))
    alert = alert_services.approve_alert(alert, officer)
    return alert_services.publish_alert(alert, officer)


# --- The ward itself ---


def test_a_ward_cannot_be_both_pilot_and_test(test_ward):
    test_ward.is_pilot = True
    with pytest.raises(IntegrityError), transaction.atomic():
        test_ward.save()


def test_ward_list_hides_test_wards_unless_asked(api, ward_a, test_ward):
    assert names(api.get("/api/wards/").json()["features"]) == [ward_a.name_en]
    asked = api.get("/api/wards/", {"include_test": "true"}).json()["features"]
    assert names(asked) == [ward_a.name_en, test_ward.name_en]
    assert {f["properties"]["is_test"] for f in asked} == {False, True}


def test_locate_ignores_test_wards_unless_asked(api, test_ward):
    lng, lat = IN_TEST_WARD
    assert api.get("/api/wards/locate/", {"lat": lat, "lng": lng}).status_code == 404
    found = api.get("/api/wards/locate/", {"lat": lat, "lng": lng, "include_test": "1"})
    assert found.json()["id"] == test_ward.id


def test_where_a_test_ward_overlaps_a_real_one_the_real_ward_wins(ward_a):
    # Created after ward_a (higher id) on exactly the same area; load_wards forbids this, but
    # the lookup must still never pick the test ward.
    Ward.objects.create(
        name_en="Overlap", name_ne="Overlap", ward_number=99, municipality="Test Municipality",
        boundary=MultiPolygon(Polygon.from_bbox((83.970, 28.200, 83.980, 28.210)), srid=4326),
        is_test=True, data_source="SIMULATED",
    )
    point = Point(*IN_WARD_A, srid=4326)
    assert Ward.containing(point) == ward_a
    assert Ward.containing(point, include_test=True) == ward_a


# --- Things inside test wards ---


def test_centres_in_test_wards_are_hidden_unless_asked(api, ward_a, test_ward):
    centre_at(*IN_WARD_A, "Real-ward centre")
    test_centre = centre_at(*IN_TEST_WARD, "Test-ward centre")
    assert test_centre.ward == test_ward  # a SIMULATED centre may belong to a test ward

    assert names(api.get("/api/evacuation-centres/").json()["features"]) == ["Real-ward centre"]
    asked = api.get("/api/evacuation-centres/", {"include_test": "true"}).json()["features"]
    assert names(asked) == ["Real-ward centre", "Test-ward centre"]


def test_offline_bundle_hides_test_wards_and_their_centres_unless_asked(api, ward_a, test_ward):
    centre_at(*IN_TEST_WARD, "Test-ward centre")
    public = api.get("/api/offline-bundle/").json()
    assert names(public["wards"]["features"]) == [ward_a.name_en]
    assert public["evacuation_centres"]["features"] == []

    asked = api.get("/api/offline-bundle/", {"include_test": "true"}).json()
    assert names(asked["wards"]["features"]) == [ward_a.name_en, test_ward.name_en]
    assert names(asked["evacuation_centres"]["features"]) == ["Test-ward centre"]
    assert asked["version"] != public["version"]


def test_monitoring_points_in_test_wards_belong_to_them(test_ward):
    point = MonitoringPoint.objects.create(name="Test point", location=Point(*IN_TEST_WARD, srid=4326))
    assert point.ward == test_ward


# --- Risk ---


def test_engine_assesses_test_wards_but_the_public_risk_list_leaves_them_out(api, ward_a, test_ward):
    assessed = {a.ward_id for a in engine.run()}
    assert assessed == {ward_a.id, test_ward.id}

    public = {r["ward"] for r in api.get("/api/risk/current/").json()["results"]}
    asked = {r["ward"] for r in api.get("/api/risk/current/", {"include_test": "true"}).json()["results"]}
    assert public == {ward_a.id}
    assert asked == {ward_a.id, test_ward.id}


# --- Alerts ---


def test_alert_only_for_test_wards_is_left_out_of_the_public_list(api, officer, ward_a, test_ward):
    test_only = published_alert(officer, [test_ward])
    both = published_alert(officer, [ward_a, test_ward])

    def ids(**params):
        return sorted(a["id"] for a in api.get("/api/alerts/active/", params).json())

    assert ids() == [both.id]
    assert ids(include_test="true") == sorted([test_only.id, both.id])
    assert ids(ward=test_ward.id) == [both.id]
    assert ids(ward=test_ward.id, include_test="true") == sorted([test_only.id, both.id])
    lng, lat = IN_TEST_WARD
    assert ids(lat=lat, lng=lng) == []  # the point is in no real ward
    assert ids(lat=lat, lng=lng, include_test="true") == sorted([test_only.id, both.id])


# --- Reports ---


def submit(user, lng, lat, **extra):
    return report_services.submit_report(user, {"hazard_type": "FLOOD", "latitude": lat, "longitude": lng, **extra})


def test_a_real_report_is_never_put_in_a_test_ward(test_ward):
    citizen = User.objects.create_user("9833333333", "Test-pass-4821", full_name="Citizen", role="CITIZEN")
    report = submit(citizen, *IN_TEST_WARD)
    assert report.is_simulated is False
    assert report.ward is None  # outside every pilot ward


def test_a_simulated_report_can_be_in_a_test_ward(test_ward):
    tester = User.objects.create_user(
        "9844444444", "Test-pass-4821", full_name="Tester", role="CITIZEN", is_test_account=True
    )
    report = submit(tester, *IN_TEST_WARD)
    assert report.is_simulated is True
    assert report.ward == test_ward


def test_verified_reports_in_test_wards_are_hidden_from_the_public_map(api, officer, ward_a, test_ward):
    tester = User.objects.create_user(
        "9844444444", "Test-pass-4821", full_name="Tester", role="CITIZEN", is_test_account=True
    )
    for place in (IN_WARD_A, IN_TEST_WARD):
        report = submit(tester, *place)
        report = report_services.start_review(report, officer)
        report_services.verify_report(report, officer, "Checked (test).")

    public = api.get("/api/reports/verified/").json()["features"]
    asked = api.get("/api/reports/verified/", {"include_test": "true"}).json()["features"]
    assert [f["properties"]["ward"] for f in public] == [ward_a.id]
    assert sorted(f["properties"]["ward"] for f in asked) == sorted([ward_a.id, test_ward.id])
