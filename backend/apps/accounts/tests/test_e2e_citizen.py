"""Tests for the e2e_citizen command (the citizen test account for Playwright)."""
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.models import User

pytestmark = pytest.mark.django_db

PASSWORD = "Sim-citizen-pass-7310"


def run(monkeypatch, password=PASSWORD, phone="9800000098"):
    monkeypatch.setenv("E2E_CITIZEN_PASSWORD", password)
    call_command("e2e_citizen", phone=phone)


def test_creates_the_citizen_and_resets_its_password(monkeypatch):
    run(monkeypatch)
    user = User.objects.get(phone="9800000098")
    assert (user.role, user.full_name) == ("CITIZEN", "E2E Test Citizen (SIMULATED)")
    assert user.is_test_account
    assert user.check_password(PASSWORD)

    run(monkeypatch, password="Another-sim-pass-9921")
    user.refresh_from_db()
    assert user.check_password("Another-sim-pass-9921")
    assert User.objects.filter(phone="9800000098").count() == 1


def test_refuses_someone_elses_account(monkeypatch):
    other = User.objects.create_user("9800000098", "Real-person-pass-1", full_name="Real Person")
    with pytest.raises(CommandError, match="not the e2e citizen"):
        run(monkeypatch)
    other.refresh_from_db()
    assert other.check_password("Real-person-pass-1")


def test_needs_a_password(monkeypatch):
    with pytest.raises(CommandError, match="E2E_CITIZEN_PASSWORD"):
        run(monkeypatch, password="")
