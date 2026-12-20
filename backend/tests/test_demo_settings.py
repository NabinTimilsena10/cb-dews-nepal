"""The demo settings (config/settings/demo.py) used by "docker compose --profile demo"."""
import importlib
import sys

import pytest


@pytest.fixture
def demo_settings(monkeypatch):
    """Load demo.py as it would start on a laptop at 192.168.1.50 (a made-up LAN address)."""
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "192.168.1.50,localhost,127.0.0.1")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://192.168.1.50")
    monkeypatch.setenv("CSRF_TRUSTED_ORIGINS", "http://192.168.1.50,http://localhost")
    # Re-read base.py too, so it sees the variables above.
    for name in ("config.settings.demo", "config.settings.base"):
        sys.modules.pop(name, None)
    module = importlib.import_module("config.settings.demo")
    yield module
    for name in ("config.settings.demo", "config.settings.base"):
        sys.modules.pop(name, None)


def test_debug_is_off(demo_settings):
    assert demo_settings.DEBUG is False


def test_addresses_come_from_the_environment(demo_settings):
    assert demo_settings.ALLOWED_HOSTS == ["192.168.1.50", "localhost", "127.0.0.1"]
    assert demo_settings.CORS_ALLOWED_ORIGINS == ["http://192.168.1.50"]
    assert demo_settings.CSRF_TRUSTED_ORIGINS == ["http://192.168.1.50", "http://localhost"]


def test_plain_http_works_on_the_lan(demo_settings):
    # Secure cookies would never be sent back over http://, so login would fail.
    assert demo_settings.SECURE_SSL_REDIRECT is False
    assert demo_settings.SESSION_COOKIE_SECURE is False
    assert demo_settings.CSRF_COOKIE_SECURE is False
    assert demo_settings.WEB_REFRESH_COOKIE_SECURE is False


def test_nginx_is_the_one_trusted_proxy(demo_settings):
    assert demo_settings.REST_FRAMEWORK["NUM_PROXIES"] == 1
    # The other API settings are kept.
    assert demo_settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["login_phone"] == "5/min"


def test_server_errors_are_logged_to_the_console(demo_settings):
    assert demo_settings.LOGGING["root"]["handlers"] == ["console"]


def test_static_files_are_collected_for_nginx(demo_settings):
    assert str(demo_settings.STATIC_ROOT).endswith("staticfiles")
