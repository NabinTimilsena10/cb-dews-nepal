"""Tests for /api/auth/. All people and numbers here are made up."""
import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User

PHONE = "9800000001"
PASSWORD = "Test-pass-4821"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def reset_rate_limits():
    """Rate limit counters live in the cache, so clear it before each test."""
    cache.clear()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def user():
    return User.objects.create_user(PHONE, PASSWORD, full_name="Test User")


def login(api, phone=PHONE, password=PASSWORD):
    return api.post("/api/auth/login/", {"phone": phone, "password": password})


def use_token(api, access):
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")


def register(api, **changes):
    data = {"phone": PHONE, "full_name": "Test User", "password": PASSWORD, "preferred_language": "en"}
    return api.post("/api/auth/register/", data | changes)


# --- Register ---

def test_register_always_creates_a_citizen(api):
    response = register(api, role="ADMIN", is_staff=True, is_superuser=True)

    assert response.status_code == 201
    assert response.json()["role"] == "CITIZEN"
    assert "password" not in response.json()
    user = User.objects.get(phone=PHONE)
    assert user.role == User.Role.CITIZEN
    assert user.preferred_language == "en"
    assert not user.is_staff
    assert not user.is_superuser
    assert user.check_password(PASSWORD)


def test_register_rejects_duplicate_phone_in_another_format(api, user):
    response = register(api, phone="+977 9800000001")

    assert response.status_code == 400
    assert "phone" in response.json()


@pytest.mark.parametrize("field, value", [("phone", "12345"), ("password", "12345678")])
def test_register_rejects_bad_input(api, field, value):
    response = register(api, **{field: value})

    assert response.status_code == 400
    assert field in response.json()
    assert User.objects.count() == 0


# --- Login ---

@pytest.mark.parametrize("phone", [PHONE, "+977 9800000001"])
def test_login_returns_tokens_and_user(api, user, phone):
    response = login(api, phone=phone)

    assert response.status_code == 200
    data = response.json()
    assert data["access"] and data["refresh"]
    assert data["user"]["phone"] == PHONE
    assert data["user"]["role"] == "CITIZEN"


def test_login_fails_the_same_way_for_wrong_password_and_unknown_phone(api, user):
    wrong_password = login(api, password="wrong")
    unknown_phone = login(api, phone="9800000002")

    assert wrong_password.status_code == unknown_phone.status_code == 401
    assert wrong_password.json() == unknown_phone.json()


def test_inactive_user_cannot_login(api, user):
    user.is_active = False
    user.save()

    assert login(api).status_code == 401


def test_login_is_rate_limited_per_phone(api, user):
    for _ in range(5):
        assert login(api, password="wrong").status_code == 401

    # Writing the number differently, or faking the IP address, does not help.
    assert login(api, phone="+977 9800000001").status_code == 429
    api.credentials(HTTP_X_FORWARDED_FOR="203.0.113.9")
    assert login(api).status_code == 429


def test_register_is_rate_limited_and_ignores_faked_ip(api):
    for _ in range(20):
        assert register(api, phone="bad").status_code == 400

    api.credentials(HTTP_X_FORWARDED_FOR="203.0.113.9")
    assert register(api).status_code == 429


# --- Refresh and logout ---

def test_refresh_rotates_and_blacklists_the_old_token(api, user):
    old = login(api).json()["refresh"]

    response = api.post("/api/auth/refresh/", {"refresh": old})

    assert response.status_code == 200
    new = response.json()["refresh"]
    assert new != old
    assert api.post("/api/auth/refresh/", {"refresh": old}).status_code == 401
    assert api.post("/api/auth/refresh/", {"refresh": new}).status_code == 200


def test_logout_blacklists_the_refresh_token(api, user):
    refresh = login(api).json()["refresh"]

    assert api.post("/api/auth/logout/", {"refresh": refresh}).status_code == 200
    assert api.post("/api/auth/refresh/", {"refresh": refresh}).status_code == 401


# --- Me ---

def test_me_requires_a_token(api):
    assert api.get("/api/auth/me/").status_code == 401


def test_me_shows_and_updates_own_profile(api, user):
    use_token(api, login(api).json()["access"])

    assert api.get("/api/auth/me/").json()["phone"] == PHONE
    response = api.patch("/api/auth/me/", {"full_name": "New Name", "preferred_language": "en"})

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.full_name == "New Name"
    assert user.preferred_language == "en"


def test_user_cannot_change_own_role_phone_or_staff_status(api, user):
    use_token(api, login(api).json()["access"])

    api.patch(
        "/api/auth/me/",
        {"role": "ADMIN", "phone": "9800000002", "is_staff": True, "is_superuser": True},
    )

    user.refresh_from_db()
    assert user.role == User.Role.CITIZEN
    assert user.phone == PHONE
    assert not user.is_staff
    assert not user.is_superuser


# --- Public pages ---

@pytest.mark.parametrize("url", ["/api/health/", "/api/schema/", "/api/docs/"])
def test_public_pages_need_no_login(api, url):
    assert api.get(url).status_code == 200
