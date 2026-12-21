"""Tests for the web dashboard login (/api/auth/web/): cookie flags, CSRF and token rotation.

APIClient(enforce_csrf_checks=True) behaves like a real browser here: Django's test client
normally skips CSRF checks, which would hide a missing protection.
"""
from datetime import datetime, timedelta, timezone

import pytest
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient

from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts.models import User

pytestmark = pytest.mark.django_db

WEB = "http://localhost:5173"
PHONE, PASSWORD = "9800000077", "Test-pass-4821"
COOKIE = "cbdews_refresh"


@pytest.fixture(autouse=True)
def clear_rate_limits():
    cache.clear()  # throttle counters live in the cache; start every test at zero
    yield
    cache.clear()


@pytest.fixture
def user():
    return User.objects.create_user(PHONE, PASSWORD, full_name="Web Officer", role="AUTHORITY")


@pytest.fixture
def citizen():
    """The app (/api/auth/login/) is for citizens only; staff are refused there."""
    return User.objects.create_user("9800000078", PASSWORD, full_name="App Citizen")


@pytest.fixture
def browser():
    return APIClient(enforce_csrf_checks=True)


def csrf(client):
    """What the React app does first: GET csrf/ and keep the token in memory."""
    response = client.get("/api/auth/web/csrf/")
    assert response.status_code == 200
    assert "csrftoken" in response.cookies
    return response.json()["csrf_token"]


def login(client, password=PASSWORD, token=None):
    token = token if token is not None else csrf(client)
    return client.post("/api/auth/web/login/", {"phone": PHONE, "password": password}, format="json", HTTP_X_CSRFTOKEN=token)


# --- Login ---


def test_login_returns_access_in_body_and_refresh_only_in_a_cookie(browser, user):
    response = login(browser)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access", "user"}  # no refresh token readable by JavaScript
    assert body["user"]["role"] == "AUTHORITY"
    assert response.cookies[COOKIE].value


def test_refresh_cookie_flags(browser, user):
    cookie = login(browser).cookies[COOKIE]

    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    assert cookie["path"] == "/api/auth/web/"
    assert not cookie["secure"]  # development runs on http://localhost
    # A browser-session cookie: no expiry date, so the browser drops it when it is closed.
    assert cookie["max-age"] == "" and cookie["expires"] == ""


@override_settings(WEB_REFRESH_COOKIE_SECURE=True)
def test_refresh_cookie_is_secure_when_configured(browser, user):
    assert login(browser).cookies[COOKIE]["secure"] is True


def test_production_settings_make_the_cookie_secure():
    from config.settings import prod

    assert prod.WEB_REFRESH_COOKIE_SECURE is True


def test_wrong_password_gives_401_and_no_cookie(browser, user):
    response = login(browser, password="wrong-password")

    assert response.status_code == 401
    assert COOKIE not in response.cookies


def test_login_without_csrf_token_is_refused(browser, user):
    csrf(browser)  # has the cookie, but does not send the header
    response = browser.post("/api/auth/web/login/", {"phone": PHONE, "password": PASSWORD}, format="json")

    assert response.status_code == 403
    assert "CSRF" in response.json()["detail"]
    assert COOKIE not in response.cookies


def test_login_with_a_made_up_csrf_token_is_refused(browser, user):
    csrf(browser)
    assert login(browser, token="x" * 64).status_code == 403


@override_settings(CSRF_TRUSTED_ORIGINS=[WEB])
def test_login_from_the_web_app_origin_is_accepted(browser, user):
    token = csrf(browser)
    response = browser.post(
        "/api/auth/web/login/", {"phone": PHONE, "password": PASSWORD}, format="json",
        HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN=WEB,
    )
    assert response.status_code == 200


@override_settings(CSRF_TRUSTED_ORIGINS=[WEB])
def test_login_from_another_website_is_refused(browser, user):
    token = csrf(browser)
    response = browser.post(
        "/api/auth/web/login/", {"phone": PHONE, "password": PASSWORD}, format="json",
        HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN="http://evil.example",
    )
    assert response.status_code == 403


def test_login_is_rate_limited_with_retry_after(browser, user):
    token = csrf(browser)
    for _ in range(5):  # login_phone: 5/min
        assert login(browser, password="wrong-password", token=token).status_code == 401
    response = login(browser, token=token)

    assert response.status_code == 429
    assert int(response["Retry-After"]) > 0


# --- Refresh ---


def test_refresh_gives_a_new_access_token_and_rotates_the_cookie(browser, user):
    first = login(browser)
    old_cookie = first.cookies[COOKIE].value
    token = csrf(browser)

    response = browser.post("/api/auth/web/refresh/", HTTP_X_CSRFTOKEN=token)

    assert response.status_code == 200
    assert set(response.json()) == {"access", "user"}
    assert response.json()["user"]["phone"] == PHONE
    assert response.cookies[COOKIE].value not in ("", old_cookie)
    assert response.cookies[COOKIE]["httponly"] is True


def test_old_refresh_cookie_cannot_be_used_again(browser, user):
    old_cookie = login(browser).cookies[COOKIE].value
    token = csrf(browser)
    assert browser.post("/api/auth/web/refresh/", HTTP_X_CSRFTOKEN=token).status_code == 200

    browser.cookies[COOKIE] = old_cookie  # e.g. a stolen copy of the old cookie
    assert browser.post("/api/auth/web/refresh/", HTTP_X_CSRFTOKEN=token).status_code == 401


def test_refresh_without_cookie_is_401(browser):
    token = csrf(browser)
    response = browser.post("/api/auth/web/refresh/", HTTP_X_CSRFTOKEN=token)

    assert response.status_code == 401


def test_refresh_without_csrf_token_is_refused(browser, user):
    login(browser)
    assert browser.post("/api/auth/web/refresh/").status_code == 403


def test_refresh_is_refused_for_a_deactivated_account(browser, user):
    login(browser)
    token = csrf(browser)
    User.objects.filter(pk=user.pk).update(is_active=False)

    assert browser.post("/api/auth/web/refresh/", HTTP_X_CSRFTOKEN=token).status_code == 401


def test_new_access_token_works_on_the_api(browser, user):
    access = login(browser).json()["access"]
    response = APIClient().get("/api/auth/me/", HTTP_AUTHORIZATION=f"Bearer {access}")

    assert response.status_code == 200
    assert response.json()["phone"] == PHONE


# --- Logout ---


def test_logout_blacklists_the_token_and_clears_the_cookie(browser, user):
    old_cookie = login(browser).cookies[COOKIE].value
    token = csrf(browser)

    response = browser.post("/api/auth/web/logout/", HTTP_X_CSRFTOKEN=token)

    assert response.status_code == 204
    cleared = response.cookies[COOKIE]
    assert cleared.value == ""
    assert int(cleared["max-age"]) == 0
    assert cleared["path"] == "/api/auth/web/"

    browser.cookies[COOKIE] = old_cookie
    assert browser.post("/api/auth/web/refresh/", HTTP_X_CSRFTOKEN=token).status_code == 401


def test_logout_without_csrf_token_is_refused(browser, user):
    login(browser)
    assert browser.post("/api/auth/web/logout/").status_code == 403


def test_logout_without_a_cookie_still_succeeds(browser):
    token = csrf(browser)
    assert browser.post("/api/auth/web/logout/", HTTP_X_CSRFTOKEN=token).status_code == 204


# --- CORS for the web app, and the mobile endpoints are unchanged ---


@override_settings(CORS_ALLOWED_ORIGINS=[WEB])
def test_web_app_origin_may_send_cookies_and_read_retry_after(client):
    response = client.options(
        "/api/auth/web/login/", HTTP_ORIGIN=WEB, HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,x-csrftoken",
    )
    assert response["Access-Control-Allow-Origin"] == WEB
    assert response["Access-Control-Allow-Credentials"] == "true"
    assert "x-csrftoken" in response["Access-Control-Allow-Headers"]

    get = client.get("/api/health/", HTTP_ORIGIN=WEB)
    assert "Retry-After" in get["Access-Control-Expose-Headers"]


def test_mobile_login_still_returns_both_tokens_without_csrf_or_cookie(browser, citizen):
    response = browser.post("/api/auth/login/", {"phone": citizen.phone, "password": PASSWORD}, format="json")

    assert response.status_code == 200
    assert {"access", "refresh", "user"} <= set(response.json())
    assert COOKIE not in response.cookies


# --- The web session lasts at most 8 hours from the login ---


def refresh(client):
    return client.post("/api/auth/web/refresh/", HTTP_X_CSRFTOKEN=csrf(client))


def claims(cookie_value):
    return RefreshToken(cookie_value, verify=False).payload


@pytest.fixture
def clock(monkeypatch):
    """Move Simple JWT's clock: clock.forward(hours=7) (tokens read the time when they are made)."""
    real = datetime.now(tz=timezone.utc)

    class Clock:
        offset = timedelta()

        def forward(self, **delta):
            self.offset = timedelta(**delta)

    c = Clock()
    monkeypatch.setattr("rest_framework_simplejwt.tokens.aware_utcnow", lambda: real + c.offset)
    return c


def test_web_tokens_end_eight_hours_after_the_login(browser, user):
    before = datetime.now(tz=timezone.utc).timestamp()
    response = login(browser)

    payload = claims(response.cookies[COOKIE].value)
    assert before + 8 * 3600 - 5 <= payload["web_session_end"] <= before + 8 * 3600 + 5
    assert payload["exp"] == payload["web_session_end"]  # not 30 days
    access = AccessToken(response.json()["access"])
    assert access["exp"] <= payload["web_session_end"]


def test_refreshing_does_not_extend_the_session(browser, user, clock):
    end = claims(login(browser).cookies[COOKIE].value)["web_session_end"]

    clock.forward(hours=7, minutes=59)
    response = refresh(browser)
    assert response.status_code == 200
    payload = claims(response.cookies[COOKIE].value)
    assert payload["web_session_end"] == end and payload["exp"] == end  # the same end, not a new 8 hours
    assert AccessToken(response.json()["access"], verify=False)["exp"] <= end  # 1 minute left, not 15

    clock.forward(hours=8, minutes=1)
    response = refresh(browser)
    assert response.status_code == 401  # the working day is over: log in again


def test_an_old_thirty_day_web_cookie_is_refused(browser, user):
    """A cookie from before this rule, or a mobile refresh token put into the cookie."""
    mobile = str(RefreshToken.for_user(user))  # a plain 30-day token, like the old cookies
    assert "web_session_end" not in claims(mobile)
    browser.cookies[COOKIE] = mobile

    assert refresh(browser).status_code == 401


def test_logout_still_works_for_a_web_session(browser, user):
    login(browser)
    browser.post("/api/auth/web/logout/", HTTP_X_CSRFTOKEN=csrf(browser))
    assert refresh(browser).status_code == 401


def test_the_mobile_app_keeps_its_thirty_day_session(browser, citizen, clock):
    tokens = browser.post("/api/auth/login/", {"phone": citizen.phone, "password": PASSWORD}, format="json").json()
    assert claims(tokens["refresh"])["exp"] - datetime.now(tz=timezone.utc).timestamp() > 29 * 24 * 3600

    clock.forward(days=2)  # long after a web session would have ended
    response = browser.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
    assert response.status_code == 200
    assert "web_session_end" not in claims(response.json()["refresh"])
