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


# --- The app is for citizens only: staff use the web dashboard (8-hour session) ---

STAFF_ROLES = [User.Role.COORDINATOR, User.Role.AUTHORITY, User.Role.ADMIN]


def make_staff(role):
    return User.objects.create_user(PHONE, PASSWORD, full_name="Test Staff", role=role)


def citizen_tokens_of(user):
    """Tokens the app could still hold from before staff were refused (or from before a role change)."""
    from rest_framework_simplejwt.tokens import RefreshToken
    refresh = RefreshToken.for_user(user)
    return str(refresh), str(refresh.access_token)


@pytest.mark.parametrize("role", STAFF_ROLES)
def test_app_login_refuses_staff_with_a_bilingual_message_and_no_tokens(api, role):
    from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
    make_staff(role)

    response = login(api)

    assert response.status_code == 401
    body = response.json()
    assert body["code"] == "staff_use_dashboard"
    assert body["detail"] == ("Staff accounts cannot log in to the app. Please use the authority dashboard. "
                              "To report hazards, register a separate citizen account.")
    assert "ड्यासबोर्ड" in body["detail_ne"]
    assert "access" not in body and "refresh" not in body
    assert OutstandingToken.objects.count() == 0


def test_staff_with_a_wrong_password_get_the_normal_wrong_login_answer(api):
    """The staff message is only shown after the right password, so it reveals nothing."""
    make_staff(User.Role.AUTHORITY)

    response = login(api, password="Wrong-pass-0000")

    assert response.status_code == 401
    assert response.json().get("code") != "staff_use_dashboard"


@pytest.mark.parametrize("role", STAFF_ROLES)
def test_an_existing_app_token_of_a_staff_account_stops_working_on_refresh(api, role):
    staff = make_staff(role)
    refresh, _ = citizen_tokens_of(staff)

    response = api.post("/api/auth/refresh/", {"refresh": refresh})

    assert response.status_code == 401
    assert response.json()["code"] == "staff_use_dashboard"
    assert "access" not in response.json()
    # The token is cancelled, so it cannot be tried again later (e.g. after a role change back).
    staff.role = User.Role.CITIZEN
    staff.save()
    assert api.post("/api/auth/refresh/", {"refresh": refresh}).status_code == 401


def test_a_citizen_promoted_to_staff_loses_the_app_session_on_the_next_refresh(api, user):
    tokens = login(api).json()
    user.role = User.Role.AUTHORITY
    user.save()

    response = api.post("/api/auth/refresh/", {"refresh": tokens["refresh"]})

    assert response.status_code == 401
    assert response.json()["code"] == "staff_use_dashboard"


def test_a_web_dashboard_refresh_token_cannot_be_refreshed_in_the_app(api):
    """Otherwise a web token could come back as a 30-day app token and escape the 8-hour session."""
    from apps.accounts.web_auth import WebRefreshToken
    staff = make_staff(User.Role.AUTHORITY)
    web_refresh = WebRefreshToken.start_session(str(WebRefreshToken.for_user(staff)))

    response = api.post("/api/auth/refresh/", {"refresh": str(web_refresh)})

    assert response.status_code == 401
    assert "access" not in response.json()


def test_refresh_with_a_broken_token_is_401(api):
    assert api.post("/api/auth/refresh/", {"refresh": "not-a-token"}).status_code == 401


def test_citizen_app_login_and_refresh_still_work(api, user):
    tokens = login(api).json()
    assert tokens["user"]["role"] == "CITIZEN"

    response = api.post("/api/auth/refresh/", {"refresh": tokens["refresh"]})

    assert response.status_code == 200
    use_token(api, response.json()["access"])
    assert api.get("/api/auth/me/").status_code == 200


@pytest.mark.parametrize("role", STAFF_ROLES)
def test_staff_still_log_in_on_the_web_dashboard(role):
    make_staff(role)
    browser = APIClient(enforce_csrf_checks=True)
    csrf = browser.get("/api/auth/web/csrf/").json()["csrf_token"]

    response = browser.post("/api/auth/web/login/", {"phone": PHONE, "password": PASSWORD},
                            format="json", HTTP_X_CSRFTOKEN=csrf)

    assert response.status_code == 200
    assert response.json()["user"]["role"] == role
