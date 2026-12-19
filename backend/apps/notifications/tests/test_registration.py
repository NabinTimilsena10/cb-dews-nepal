"""POST /api/devices/register/ and /api/devices/unregister/."""
import pytest
from django.core.cache import cache

from apps.notifications.models import Device
from apps.notifications.views import DeviceIPThrottle

from .conftest import make_device

pytestmark = pytest.mark.django_db

REGISTER = "/api/devices/register/"
UNREGISTER = "/api/devices/unregister/"
FID = "cSIMULATEDfid-test_001"  # 22 characters, like a real Firebase Installation ID


@pytest.fixture(autouse=True)
def clear_rate_limits():
    """Rate limit counters live in the cache, so clear it before each test."""
    cache.clear()


def body(ward, **changes):
    data = {"push_id": FID, "push_id_type": "FID", "platform": "ANDROID", "language": "ne", "ward_ids": [ward.pk]}
    data.update(changes)
    return data


def test_register_without_an_account(api, ward_a):
    response = api.post(REGISTER, body(ward_a), format="json")

    assert response.status_code == 201
    assert response.data["ward_ids"] == [ward_a.pk] and response.data["is_active"] is True
    assert "push_id" not in response.data
    device = Device.objects.get()
    assert (device.push_id, device.push_id_type, device.language, device.user) == (FID, "FID", "ne", None)
    assert device.last_seen is not None


def test_registering_again_updates_the_same_device(api, ward_a, ward_b):
    make_device(FID, [ward_a], language="ne", is_active=False)

    response = api.post(REGISTER, body(ward_a, language="en", ward_ids=[ward_b.pk]), format="json")

    assert response.status_code == 200
    device = Device.objects.get()
    assert device.language == "en" and device.is_active
    assert list(device.wards.all()) == [ward_b]


def test_logged_in_user_is_linked(api, ward_a, login_as):
    user = login_as("CITIZEN")
    api.post(REGISTER, body(ward_a), format="json")
    assert Device.objects.get().user == user


def test_a_bad_login_token_does_not_block_registration(api, ward_a):
    api.credentials(HTTP_AUTHORIZATION="Bearer expired-or-wrong")
    assert api.post(REGISTER, body(ward_a), format="json").status_code == 201


@pytest.mark.parametrize(
    "changes, field",
    [
        ({"push_id": ""}, "push_id"),
        ({"push_id": "short"}, "push_id"),
        ({"push_id": "has spaces in the middle of it", "push_id_type": "TOKEN"}, "push_id"),
        ({"push_id": "x" * 513, "push_id_type": "TOKEN"}, "push_id"),
        ({"push_id": "cSIMULATEDfid-test_0012"}, "push_id"),  # FID with 23 characters
        ({"push_id": "cSIMULATEDfid-test.01"}, "push_id"),  # FID with a character not allowed
        ({"push_id_type": "APNS"}, "push_id_type"),
        ({"platform": "NOKIA"}, "platform"),
        ({"language": "hi"}, "language"),
        ({"ward_ids": []}, "ward_ids"),
        ({"ward_ids": [999999]}, "ward_ids"),
        ({"ward_ids": "1"}, "ward_ids"),
    ],
)
def test_registration_validates_input(api, ward_a, changes, field):
    response = api.post(REGISTER, body(ward_a, **changes), format="json")
    assert response.status_code == 400
    assert field in response.data
    assert not Device.objects.exists()


def test_missing_fields_are_reported(api):
    response = api.post(REGISTER, {}, format="json")
    assert response.status_code == 400
    assert set(response.data) == {"push_id", "push_id_type", "platform", "language", "ward_ids"}


def test_a_registration_token_is_still_accepted(api, ward_a):
    token = "SIMULATED-registration-token:" + "x" * 120
    response = api.post(REGISTER, body(ward_a, push_id=token, push_id_type="TOKEN"), format="json")
    assert response.status_code == 201
    assert Device.objects.get().push_id_type == "TOKEN"


def test_unregister_switches_the_device_off(api, ward_a, login_as):
    device = make_device(FID, [ward_a])
    device.user = login_as("CITIZEN")
    device.save()
    api.force_authenticate(None)

    assert api.post(UNREGISTER, {"push_id": FID}, format="json").status_code == 204
    device.refresh_from_db()
    assert not device.is_active and device.user is None


def test_unregister_unknown_id_gives_the_same_answer(api):
    assert api.post(UNREGISTER, {"push_id": FID}, format="json").status_code == 204


def test_registration_is_rate_limited(api, ward_a, monkeypatch):
    monkeypatch.setattr(DeviceIPThrottle, "rate", "2/hour", raising=False)
    for _ in range(2):
        assert api.post(REGISTER, body(ward_a), format="json").status_code in (200, 201)
    assert api.post(REGISTER, body(ward_a), format="json").status_code == 429
