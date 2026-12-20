"""The reports API: who may do what, upload limits, the rate limit, and privacy of the
public endpoint. All people, places and photos are made up (SIMULATED)."""
from datetime import timedelta

import pytest
from django.utils import timezone
from PIL import Image

from apps.reports.demo import demo_photo, has_gps
from apps.reports.models import HazardReport

from .conftest import INSIDE, OUTSIDE, north_of, upload

pytestmark = pytest.mark.django_db

PRIVATE_WORDS = ["reporter", "phone", "full_name", "description", "photo", "review_note", "reviewed_by"]


def submit(api, photos=(), **fields):
    data = {"hazard_type": "FLOOD", "description": "Water on the road (test).", **INSIDE, **fields}
    if photos:
        data["photos"] = list(photos)
    return api.post("/api/reports/", data, format="multipart")


# --- Submitting (citizen) ---


def test_visitor_cannot_submit(api, ward_a):
    assert submit(api).status_code == 401


def test_citizen_submits_with_photos(api, citizen, ward_a):
    api.force_authenticate(citizen)
    response = submit(api, [upload(), upload(demo_photo("PNG"), "b.png", "image/png")], location_accuracy_m=12.5)
    assert response.status_code == 201, response.content
    body = response.json()
    assert body["status"] == "SUBMITTED"
    assert body["ward"] == ward_a.pk and body["in_pilot_area"] is True
    assert body["latitude"] == pytest.approx(INSIDE["latitude"])
    assert body["location_accuracy_m"] == 12.5
    assert len(body["photos"]) == 2
    assert HazardReport.objects.get().reporter == citizen


def test_outside_the_pilot_area_is_accepted_and_flagged(api, citizen, ward_a):
    api.force_authenticate(citizen)
    body = submit(api, **OUTSIDE).json()
    assert body["ward"] is None and body["in_pilot_area"] is False


def test_photo_downloaded_by_the_reporter_has_no_gps(api, citizen, ward_a):
    """End to end through the API: upload a JPEG with GPS EXIF, download it, the GPS is gone."""
    api.force_authenticate(citizen)
    original = demo_photo()
    assert has_gps(original)
    photo = submit(api, [upload(original)]).json()["photos"][0]
    for url in (photo["url"], photo["thumbnail_url"]):
        response = api.get(url)
        assert response.status_code == 200
        assert response["Content-Type"] == "image/jpeg"
        data = b"".join(response.streaming_content)
        assert not has_gps(data) and b"Exif" not in data


@pytest.mark.parametrize("data, name, content_type", [
    (b"%PDF-1.7", "x.jpg", "image/jpeg"),  # lies about its type
    (b"GIF89a....", "x.gif", "image/gif"),
])
def test_wrong_file_type_is_refused(api, citizen, ward_a, data, name, content_type):
    api.force_authenticate(citizen)
    response = submit(api, [upload(data, name, content_type)])
    assert response.status_code == 400
    assert "not a valid JPEG, PNG or WebP" in response.json()["detail"]
    assert not HazardReport.objects.exists()


def test_photo_over_5_mb_is_refused(api, citizen, ward_a):
    api.force_authenticate(citizen)
    response = submit(api, [upload(b"\xff\xd8" + b"0" * (5 * 1024 * 1024))])
    assert response.status_code == 400
    assert "larger than 5 MB" in response.json()["detail"]


def test_more_than_three_photos_is_refused(api, citizen, ward_a):
    api.force_authenticate(citizen)
    response = submit(api, [upload() for _ in range(4)])
    assert response.status_code == 400
    assert "photos" in response.json()
    assert not HazardReport.objects.exists()


@pytest.mark.parametrize("fields, error_field", [
    ({"hazard_type": "EARTHQUAKE"}, "hazard_type"),  # earthquakes are never reported here (D1)
    ({"latitude": 95}, "latitude"),
    ({"observed_at": (timezone.now() + timedelta(hours=2)).isoformat()}, "observed_at"),
    ({"observed_at": (timezone.now() - timedelta(days=8)).isoformat()}, "observed_at"),
])
def test_invalid_fields(api, citizen, ward_a, fields, error_field):
    api.force_authenticate(citizen)
    response = submit(api, **fields)
    assert response.status_code == 400
    assert error_field in response.json()


def test_rate_limit_five_reports_per_hour_per_account(api, citizen, other_citizen, ward_a):
    api.force_authenticate(citizen)
    for _ in range(5):
        assert submit(api).status_code == 201
    response = submit(api)
    assert response.status_code == 429
    assert int(response["Retry-After"]) > 0
    assert HazardReport.objects.count() == 5
    api.force_authenticate(other_citizen)  # counted per account
    assert submit(api).status_code == 201


def test_mine_lists_only_my_reports_without_staff_notes(api, citizen, other_citizen, make_report):
    mine = make_report("REJECTED")
    make_report(reporter=other_citizen)
    api.force_authenticate(citizen)
    body = api.get("/api/reports/mine/").json()
    assert [r["id"] for r in body] == [mine.pk]
    assert body[0]["status"] == "REJECTED"
    assert "review_note" not in body[0] and "reviewed_by" not in body[0]


def test_photos_are_private(api, citizen, other_citizen, login_as, make_report):
    report = make_report(photos=[upload()])
    url = f"/api/reports/{report.pk}/photos/{report.photos.get().pk}/"
    assert api.get(url).status_code == 401  # not logged in
    api.force_authenticate(other_citizen)
    assert api.get(url).status_code == 404  # someone else's report
    api.force_authenticate(citizen)
    assert api.get(url).status_code == 200  # the reporter
    login_as("COORDINATOR")
    assert api.get(url + "?size=thumb").status_code == 200  # staff


# --- Staff list and detail ---


@pytest.mark.parametrize("role", ["CITIZEN", None])
def test_staff_endpoints_refuse_citizens_and_visitors(api, login_as, make_report, role):
    report = make_report()
    if role:
        login_as(role)
    for url in ("/api/reports/", f"/api/reports/{report.pk}/"):
        assert api.get(url).status_code in (401, 403)
    assert api.post(f"/api/reports/{report.pk}/start-review/").status_code in (401, 403)


def test_staff_list_filters(api, login_as, make_report, ward_a):
    flood = make_report()
    landslide = make_report("VERIFIED", hazard_type="LANDSLIDE")
    outside = make_report(place=OUTSIDE)
    login_as("COORDINATOR")

    def ids(query=""):
        return {r["id"] for r in api.get(f"/api/reports/{query}").json()}

    assert ids() == {flood.pk, landslide.pk, outside.pk}
    assert ids("?status=SUBMITTED") == {flood.pk, outside.pk}
    assert ids("?hazard_type=LANDSLIDE") == {landslide.pk}
    assert ids(f"?ward={ward_a.pk}") == {flood.pk, landslide.pk}
    assert ids("?outside=true") == {outside.pk}
    today = timezone.localdate().isoformat()
    assert ids(f"?since={today}&until={today}") == {flood.pk, landslide.pk, outside.pk}
    assert ids("?until=2020-01-01") == set()


def test_staff_detail_shows_reporter_photos_and_duplicate_hints(api, login_as, make_report, citizen):
    report = make_report(photos=[upload()])
    nearby = make_report(place=north_of(INSIDE, 120))
    login_as("AUTHORITY")
    body = api.get(f"/api/reports/{report.pk}/").json()
    assert body["reporter"] == {"id": citizen.pk, "full_name": "Citizen One", "role": "CITIZEN", "phone": "9833333333"}
    assert len(body["photos"]) == 1 and body["report"]["photo_count"] == 1
    assert [(h["id"], h["distance_m"]) for h in body["duplicate_hints"]] == [(nearby.pk, pytest.approx(120, abs=2))]
    assert body["allowed_actions"] == ["start_review"]


def test_coordinators_read_but_cannot_review(api, login_as, make_report):
    report = make_report()
    login_as("COORDINATOR")
    assert api.get(f"/api/reports/{report.pk}/").json()["allowed_actions"] == []
    assert api.post(f"/api/reports/{report.pk}/start-review/").status_code == 403


def test_review_actions_through_the_api(api, login_as, make_report):
    original = make_report()
    report = make_report()
    login_as("AUTHORITY")
    base = f"/api/reports/{report.pk}"

    assert api.post(f"{base}/verify/", {}).status_code == 400  # not under review yet
    assert api.post(f"{base}/start-review/").json()["report"]["status"] == "UNDER_REVIEW"
    response = api.post(f"{base}/reject/", {"note": ""}, format="json")
    assert response.status_code == 400 and "note" in response.json()
    response = api.post(f"{base}/mark-duplicate/", {"note": "Same flood."}, format="json")
    assert response.status_code == 400 and "duplicate_of" in response.json()
    body = api.post(f"{base}/mark-duplicate/", {"note": "Same flood.", "duplicate_of": original.pk}, format="json").json()
    assert body["report"]["status"] == "DUPLICATE"
    assert body["duplicate_of"]["id"] == original.pk
    assert body["report"]["review_note"] == "Same flood."
    assert [d["id"] for d in api.get(f"/api/reports/{original.pk}/").json()["duplicates"]] == [report.pk]


def test_create_alert_through_the_api(api, login_as, make_report, ward_a):
    report = make_report("VERIFIED")
    login_as("AUTHORITY")
    response = api.post(f"/api/reports/{report.pk}/create-alert/")
    assert response.status_code == 201
    alert = response.json()
    assert (alert["status"], alert["source_type"], alert["wards"]) == ("DRAFT", "COMMUNITY", [ward_a.pk])
    detail = api.get(f"/api/reports/{report.pk}/").json()
    assert detail["alert"]["id"] == alert["id"] and detail["allowed_actions"] == []
    # The alert's review page links back to the report.
    review = api.get(f"/api/alerts/{alert['id']}/review/").json()
    assert review["source_reports"] == [{"id": report.pk, "hazard_type": "FLOOD", "status": "VERIFIED", "is_simulated": False}]
    assert api.post(f"/api/reports/{report.pk}/create-alert/").status_code == 400  # only once


def test_withdraw_through_the_api_removes_it_from_the_public_map(api, login_as, make_report):
    report = make_report("VERIFIED")
    assert [f["id"] for f in api.get("/api/reports/verified/").json()["features"]] == [report.pk]
    login_as("AUTHORITY")
    base = f"/api/reports/{report.pk}"
    assert "withdraw" in api.get(f"{base}/").json()["allowed_actions"]

    response = api.post(f"{base}/withdraw/", {"note": ""}, format="json")
    assert response.status_code == 400 and "note" in response.json()
    body = api.post(f"{base}/withdraw/", {"note": "Developer test, not a real hazard"}, format="json").json()
    assert body["report"]["status"] == "REJECTED"
    assert api.post(f"{base}/withdraw/", {"note": "Again."}, format="json").status_code == 400  # only once

    api.force_authenticate(None)
    assert api.get("/api/reports/verified/").json()["features"] == []


def test_coordinators_cannot_withdraw(api, login_as, make_report):
    report = make_report("VERIFIED")
    login_as("COORDINATOR")
    assert api.post(f"/api/reports/{report.pk}/withdraw/", {"note": "x"}, format="json").status_code == 403


# --- Public verified reports ---


def test_public_endpoint_lists_only_recent_verified_reports(api, make_report):
    verified = make_report("VERIFIED")
    make_report("SUBMITTED")
    make_report("UNDER_REVIEW")
    make_report("REJECTED")
    old = make_report("VERIFIED", observed_at=timezone.now() - timedelta(hours=49))
    body = api.get("/api/reports/verified/").json()  # no login
    assert body["type"] == "FeatureCollection"
    assert [f["id"] for f in body["features"]] == [verified.pk]
    assert old.pk not in [f["id"] for f in body["features"]]


def test_public_endpoint_has_no_reporter_info_or_photos(api, make_report):
    make_report("VERIFIED", photos=[upload()], is_simulated=True)
    response = api.get("/api/reports/verified/")
    feature = response.json()["features"][0]
    assert set(feature["properties"]) == {"hazard_type", "observed_at", "verified_at", "ward", "is_simulated"}
    assert feature["properties"]["is_simulated"] is True
    text = response.content.decode().lower()
    for word in PRIVATE_WORDS + ["9833333333", "citizen one", "water on the road", "/photos/"]:
        assert word not in text, word
    # The point is rounded to about 11 m.
    lng, lat = feature["geometry"]["coordinates"]
    assert (lng, lat) == (round(lng, 4), round(lat, 4))


def test_overview_counts_reports_awaiting_review(api, login_as, make_report):
    make_report()
    make_report()
    make_report("UNDER_REVIEW")
    make_report("VERIFIED")
    login_as("COORDINATOR")
    assert api.get("/api/dashboard/overview/").json()["reports"] == {"submitted": 2, "under_review": 1}


def test_stored_photo_is_a_jpeg_on_disk(make_report):
    photo = make_report(photos=[upload(demo_photo("WEBP"), "x.webp", "image/webp")]).photos.get()
    with Image.open(photo.image.path) as image:
        assert image.format == "JPEG" and len(image.getexif()) == 0


# --- Sent again by the app's outbox (client_ref) and a moved pin (location_adjusted) ---

CLIENT_REF = "3f6c2a8e-0b7d-4f4e-9a51-2d8c7e1b9a10"


def test_same_client_ref_sent_again_returns_the_saved_report(api, citizen, ward_a):
    api.force_authenticate(citizen)
    first = submit(api, [upload()], client_ref=CLIENT_REF)
    again = submit(api, [upload()], client_ref=CLIENT_REF)  # the app did not get the first answer
    assert (first.status_code, again.status_code) == (201, 200)
    assert again.json()["id"] == first.json()["id"] and again.json()["client_ref"] == CLIENT_REF
    assert HazardReport.objects.count() == 1 and HazardReport.objects.get().photos.count() == 1


def test_client_ref_belongs_to_one_reporter(api, citizen, other_citizen, ward_a):
    api.force_authenticate(citizen)
    submit(api, client_ref=CLIENT_REF)
    api.force_authenticate(other_citizen)
    assert submit(api, client_ref=CLIENT_REF).status_code == 201  # someone else's: a new report
    assert HazardReport.objects.count() == 2


def test_moved_pin_is_recorded(api, citizen, ward_a, login_as):
    api.force_authenticate(citizen)
    body = submit(api, location_adjusted="true").json()
    assert body["location_adjusted"] is True and submit(api).json()["location_adjusted"] is False
    login_as("AUTHORITY")
    assert api.get(f"/api/reports/{body['id']}/").json()["report"]["location_adjusted"] is True
