"""Tests for emergency numbers, safety guidelines and the offline bundle."""
import datetime

import pytest
from django.contrib.gis.geos import Point

from apps.accounts.models import User
from apps.content.models import EmergencyContact, SafetyGuideline
from apps.geo.models import DataSource, EvacuationCentre

pytestmark = pytest.mark.django_db

NCELL_URL = "https://www.ncell.com.np/en/individual/emergency-services-information"
REPUBLICA_URL = (
    "https://myrepublica.nagariknetwork.com/news/"
    "disaster-related-hotline-number-1234-comes-into-operation-in-all-districts-34-45.html"
)


def local_contact(ward, phone="061-000000", **extra):
    """A made-up ward number (SIMULATED test data, not a real phone number)."""
    return EmergencyContact.objects.create(
        name_en="Test ward office", name_ne="परीक्षण वडा कार्यालय", category="OTHER", phone=phone,
        ward=ward, source_name="Test", source_url="https://example.org/",
        verified_on=datetime.date(2026, 12, 20), **extra,
    )


def centre(name, lng, lat, active=True):
    return EvacuationCentre.objects.create(
        name_en=name, name_ne=name, location=Point(lng, lat, srid=4326), capacity=50,
        is_active=active, data_source=DataSource.SIMULATED,
    )


# --- Seeded data ---

def test_only_the_verified_national_numbers_are_seeded_with_their_sources():
    national = {c.phone: c for c in EmergencyContact.objects.filter(ward=None)}

    assert set(national) == {"100", "101", "102", "103", "104", "1234"}
    for phone in ["100", "101", "102", "103", "104"]:
        assert national[phone].source_name == "Ncell emergency services page"
        assert national[phone].source_url == NCELL_URL
    assert national["1234"].source_name == "Ministry of Home Affairs, reported by Republica"
    assert national["1234"].source_url == REPUBLICA_URL
    assert national["100"].category == "POLICE"
    assert national["101"].category == "FIRE"
    assert national["102"].category == "AMBULANCE"
    assert national["103"].category == "TRAFFIC"
    assert national["104"].category == "OTHER"
    assert national["1234"].category == "DISASTER"
    assert all(c.verified_on == datetime.date(2026, 12, 20) for c in national.values())
    assert all(c.name_en and c.name_ne and c.is_active for c in national.values())
    # The old disaster number (replaced by 1234) and local numbers are not seeded.
    assert not EmergencyContact.objects.filter(phone="1149").exists()
    assert not EmergencyContact.objects.exclude(ward=None).exists()


def test_seeded_guidelines_cover_flood_and_landslide_in_both_languages_and_are_marked_prototype():
    guidelines = SafetyGuideline.objects.all()

    for hazard in ["FLOOD", "LANDSLIDE"]:
        for phase in ["BEFORE", "DURING", "AFTER"]:
            assert guidelines.filter(hazard=hazard, phase=phase).exists(), (hazard, phase)
    for g in guidelines:
        assert g.title_en and g.title_ne and g.body_en and g.body_ne
        assert g.is_prototype
        assert "NDRRMA" in g.source_name and "Red Cross" in g.source_name


def test_guideline_version_goes_up_only_when_the_text_changes():
    guideline = SafetyGuideline.objects.first()
    assert guideline.version == 1

    guideline.order = 99
    guideline.save()
    assert guideline.version == 1

    guideline.body_en += " Updated."
    guideline.save()
    guideline.refresh_from_db()
    assert guideline.version == 2


# --- /api/contacts/ ---

def test_contacts_are_public_cacheable_and_carry_source_and_date(api):
    response = api.get("/api/contacts/")

    assert response.status_code == 200
    assert "public" in response["Cache-Control"] and "max-age=300" in response["Cache-Control"]
    police = next(c for c in response.json() if c["phone"] == "100")
    assert police["name_ne"] == "नेपाल प्रहरी"
    assert police["source_url"] == NCELL_URL
    assert police["verified_on"] == "2026-12-20"
    assert police["ward"] is None
    # Ordered for display: police first.
    assert response.json()[0]["phone"] == "100"


def test_contacts_for_a_ward_are_the_national_numbers_plus_that_wards_own(api, ward_a, ward_b):
    local_contact(ward_a, phone="061-111111")
    local_contact(ward_b, phone="061-222222")
    local_contact(ward_a, phone="061-333333", is_active=False)

    phones = [c["phone"] for c in api.get("/api/contacts/", {"ward": ward_a.id}).json()]

    assert "061-111111" in phones and "100" in phones
    assert "061-222222" not in phones  # another ward's
    assert "061-333333" not in phones  # inactive
    assert api.get("/api/contacts/", {"ward": "abc"}).status_code == 400


# --- /api/guidelines/ ---

def test_guidelines_are_public_and_can_be_filtered(api):
    everything = api.get("/api/guidelines/")
    flood_before = api.get("/api/guidelines/", {"hazard": "FLOOD", "phase": "BEFORE"})

    assert everything.status_code == 200
    assert "max-age=300" in everything["Cache-Control"]
    assert len(everything.json()) == SafetyGuideline.objects.count()
    assert flood_before.json() and all(
        g["hazard"] == "FLOOD" and g["phase"] == "BEFORE" for g in flood_before.json()
    )
    assert {"title_ne", "body_ne", "is_prototype", "version", "source_name"} <= set(flood_before.json()[0])
    assert api.get("/api/guidelines/", {"hazard": "EARTHQUAKE"}).status_code == 400


def test_content_cannot_be_changed_through_the_api(api, login_as):
    login_as("ADMIN")
    assert api.post("/api/contacts/", {"phone": "999"}).status_code == 405
    assert api.post("/api/guidelines/", {}).status_code == 405


# --- /api/offline-bundle/ ---

def test_offline_bundle_has_contacts_guidelines_wards_and_active_centres(api, ward_a):
    centre("Open Centre", 83.975, 28.205)
    centre("Closed Centre", 83.976, 28.206, active=False)

    response = api.get("/api/offline-bundle/")

    assert response.status_code == 200
    data = response.json()
    assert {"version", "updated_at", "generated_at", "contacts", "guidelines", "wards",
            "evacuation_centres"} <= set(data)
    assert {c["phone"] for c in data["contacts"]} == {"100", "101", "102", "103", "104", "1234"}
    assert all(c["source_name"] and c["source_url"] and c["verified_on"] for c in data["contacts"])
    assert len(data["guidelines"]) == SafetyGuideline.objects.count()
    assert data["wards"]["features"][0]["geometry"]["type"] == "MultiPolygon"
    assert [c["properties"]["name_en"] for c in data["evacuation_centres"]["features"]] == ["Open Centre"]
    assert data["evacuation_centres"]["features"][0]["properties"]["ward"] == ward_a.id
    assert data["updated_at"] is not None
    assert response["ETag"] == f'"{data["version"]}"'
    assert "max-age=300" in response["Cache-Control"]


def test_offline_bundle_version_changes_only_when_the_content_changes(api):
    first = api.get("/api/offline-bundle/").json()["version"]
    assert api.get("/api/offline-bundle/").json()["version"] == first

    contact = EmergencyContact.objects.get(phone="103")
    contact.name_en = "Traffic Police (edited)"
    contact.save()
    edited = api.get("/api/offline-bundle/").json()["version"]
    assert edited != first

    contact.delete()
    assert api.get("/api/offline-bundle/").json()["version"] not in (first, edited)


def test_offline_bundle_answers_304_when_the_phone_already_has_this_version(api):
    etag = api.get("/api/offline-bundle/")["ETag"]

    same = api.get("/api/offline-bundle/", HTTP_IF_NONE_MATCH=etag)
    other = api.get("/api/offline-bundle/", HTTP_IF_NONE_MATCH='"0000"')

    assert same.status_code == 304 and not same.content
    assert same["ETag"] == etag
    assert other.status_code == 200


# --- Admin ---

def test_admin_pages_open_and_mark_prototype_guidance(client):
    admin = User.objects.create_superuser("9800000011", "Test-pass-4821", full_name="Admin")
    client.force_login(admin)

    contacts = client.get("/admin/content/emergencycontact/")
    guidelines = client.get("/admin/content/safetyguideline/")
    one = client.get(f"/admin/content/safetyguideline/{SafetyGuideline.objects.first().pk}/change/")

    assert contacts.status_code == 200 and b"Ncell emergency services page" in contacts.content
    assert guidelines.status_code == 200
    assert b"PROTOTYPE content, to be reviewed against official NDRRMA / Nepal Red Cross material" in guidelines.content
    assert one.status_code == 200 and b"must be reviewed against official NDRRMA" in one.content
