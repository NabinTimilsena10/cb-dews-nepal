"""Tests for GET /api/health/."""
from unittest.mock import patch

import pytest
from django.db import OperationalError


@pytest.mark.django_db
def test_health_reports_database_and_postgis(client):
    response = client.get("/api/health/")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "reachable"
    assert data["postgis_version"].startswith("3.")


def test_health_returns_503_without_leaking_details(client):
    with patch("config.views.connection.cursor", side_effect=OperationalError("secret detail")):
        response = client.get("/api/health/")

    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"
    assert "secret detail" not in response.content.decode()
