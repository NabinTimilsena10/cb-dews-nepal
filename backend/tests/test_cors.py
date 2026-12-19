"""CORS: only the web app's origin (CORS_ALLOWED_ORIGINS) may read the API from a browser."""
import pytest
from django.test import override_settings

WEB = "http://localhost:5173"

pytestmark = pytest.mark.django_db


@override_settings(CORS_ALLOWED_ORIGINS=[WEB])
def test_allowed_origin_gets_the_cors_header(client):
    response = client.get("/api/health/", HTTP_ORIGIN=WEB)

    assert response["Access-Control-Allow-Origin"] == WEB


@override_settings(CORS_ALLOWED_ORIGINS=[WEB])
def test_other_origin_gets_no_cors_header(client):
    response = client.get("/api/health/", HTTP_ORIGIN="http://evil.example")

    assert "Access-Control-Allow-Origin" not in response


@override_settings(CORS_ALLOWED_ORIGINS=[WEB])
def test_admin_is_never_shared_with_other_origins(client):
    response = client.get("/admin/login/", HTTP_ORIGIN=WEB)

    assert "Access-Control-Allow-Origin" not in response


@override_settings(CORS_ALLOWED_ORIGINS=[])
def test_no_origin_is_allowed_by_default(client):
    response = client.get("/api/health/", HTTP_ORIGIN=WEB)

    assert "Access-Control-Allow-Origin" not in response
