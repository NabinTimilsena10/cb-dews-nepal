"""Helpers for alert tests. Every alert made here is SIMULATED test data."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.alerts import services


def alert_data(ward, **changes):
    """Valid fields for a new alert in one ward. Override any of them with keyword arguments."""
    data = {
        "title_en": "Test flood alert", "title_ne": "परीक्षण बाढी चेतावनी",
        "message_en": "Test message.", "message_ne": "परीक्षण सन्देश।",
        "instructions_en": "Move to higher ground.", "instructions_ne": "अग्लो ठाउँमा जानुहोस्।",
        "hazard": "FLOOD", "severity": "HIGH", "source_type": "SIMULATED",
        "wards": [ward], "expires_at": timezone.now() + timedelta(hours=6),
    }
    data.update(changes)
    return data


@pytest.fixture
def officer(db):
    return User.objects.create_user("9811111111", "Test-pass-4821", full_name="Officer One", role="AUTHORITY")


@pytest.fixture
def second_officer(db):
    return User.objects.create_user("9822222222", "Test-pass-4821", full_name="Officer Two", role="AUTHORITY")


@pytest.fixture
def make_alert(officer, ward_a):
    """make_alert("PUBLISHED") returns an alert already moved to that status."""

    def _make(status="DRAFT", **changes):
        alert = services.create_alert(officer, alert_data(ward_a, **changes))
        if status in ("APPROVED", "PUBLISHED"):
            alert = services.approve_alert(alert, officer)
        if status == "PUBLISHED":
            alert = services.publish_alert(alert, officer)
        if status == "CANCELLED":
            alert = services.cancel_alert(alert, officer, "Test cancel")
        return alert

    return _make
