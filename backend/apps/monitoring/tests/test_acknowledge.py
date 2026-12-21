"""Tests for acknowledging failed downloads (services.acknowledge_run and
POST /api/monitoring/ingestion-runs/<id>/acknowledge/), and how the dashboard counts them.
All runs and accounts here are made up."""
from datetime import timedelta

import pytest
from django.db import IntegrityError
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.monitoring import services
from apps.monitoring.models import IngestionRun

pytestmark = pytest.mark.django_db
Status = IngestionRun.Status


def make_run(status=Status.FAILED, hours_ago=1, error="Pokhara-9: network error: Name or service not known"):
    run = IngestionRun.objects.create(source="MODELLED", status=status, error=error, finished_at=timezone.now())
    IngestionRun.objects.filter(pk=run.pk).update(started_at=timezone.now() - timedelta(hours=hours_ago))
    run.refresh_from_db()
    return run


def url(run):
    return f"/api/monitoring/ingestion-runs/{run.pk}/acknowledge/"


# --- Who may acknowledge ---


@pytest.mark.parametrize("role", ["AUTHORITY", "ADMIN"])
def test_authority_and_admin_can_acknowledge_with_a_note(api, login_as, role):
    user = login_as(role)
    run = make_run()

    response = api.post(url(run), {"note": "  Laptop had no internet at 13:45.  "}, format="json")

    assert response.status_code == 200
    assert response.json()["acknowledged_by"] == role  # login_as uses the role as full name
    assert response.json()["acknowledgement_note"] == "Laptop had no internet at 13:45."
    run.refresh_from_db()
    assert run.acknowledged_by == user
    assert run.acknowledged_at is not None
    assert run.status == Status.FAILED  # the run itself is not changed, and not deleted
    assert IngestionRun.objects.filter(pk=run.pk).exists()


@pytest.mark.parametrize("role", ["COORDINATOR", "CITIZEN"])
def test_other_roles_cannot_acknowledge(api, login_as, role):
    login_as(role)
    run = make_run()

    assert api.post(url(run), {}, format="json").status_code == 403
    run.refresh_from_db()
    assert run.acknowledged_at is None


def test_visitors_cannot_acknowledge(api):
    assert api.post(url(make_run()), {}, format="json").status_code in (401, 403)


# --- Rules ---


def test_it_is_written_to_the_audit_log(api, login_as):
    user = login_as("AUTHORITY")
    run = make_run(status=Status.PARTIAL)

    api.post(url(run), {"note": "Open-Meteo slow"}, format="json")

    entry = AuditLog.objects.get(action="ingestion.acknowledge")
    assert entry.actor == user
    assert (entry.target_type, entry.target_id) == ("monitoring.IngestionRun", str(run.pk))
    assert entry.details["note"] == "Open-Meteo slow"
    assert entry.details["status"] == "PARTIAL"
    assert entry.details["by"] == "AUTHORITY"


def test_the_note_is_optional(api, login_as):
    login_as("ADMIN")
    response = api.post(url(make_run()), {}, format="json")
    assert response.status_code == 200
    assert response.json()["acknowledgement_note"] == ""


def test_only_once(api, login_as):
    login_as("AUTHORITY")
    run = make_run()
    api.post(url(run), {}, format="json")

    response = api.post(url(run), {"note": "again"}, format="json")

    assert response.status_code == 400
    assert "already been acknowledged" in response.json()["detail"]
    assert AuditLog.objects.filter(action="ingestion.acknowledge").count() == 1


@pytest.mark.parametrize("status", [Status.SUCCESS, Status.RUNNING])
def test_only_failed_or_partial_runs(api, login_as, status):
    login_as("AUTHORITY")
    response = api.post(url(make_run(status=status, error="")), {}, format="json")
    assert response.status_code == 400
    assert "Only failed" in response.json()["detail"]


def test_a_too_long_note_is_refused(api, login_as):
    login_as("AUTHORITY")
    response = api.post(url(make_run()), {"note": "x" * 501}, format="json")
    assert response.status_code == 400


def test_unknown_run_is_404(api, login_as):
    login_as("AUTHORITY")
    assert api.post("/api/monitoring/ingestion-runs/999999/acknowledge/", {}, format="json").status_code == 404


def test_the_database_refuses_an_acknowledged_success(db):
    with pytest.raises(IntegrityError):
        IngestionRun.objects.create(source="MODELLED", status=Status.SUCCESS, acknowledged_at=timezone.now())


def test_a_removed_account_keeps_the_acknowledgement(login_as):
    user = login_as("AUTHORITY")
    run = services.acknowledge_run(make_run(), user, "checked")
    user.delete()
    run.refresh_from_db()
    assert run.acknowledged_at is not None and run.acknowledged_by is None
    assert AuditLog.objects.get(action="ingestion.acknowledge").details["by"] == "AUTHORITY"


# --- The dashboard's Data health card ---


def test_acknowledged_failures_move_to_reviewed_and_leave_the_red_number(api, login_as):
    real = make_run(hours_ago=2)
    reviewed = make_run(status=Status.PARTIAL, hours_ago=3)
    make_run(status=Status.SUCCESS, error="")
    services.acknowledge_run(reviewed, login_as("ADMIN"), "Development test")
    login_as("AUTHORITY")  # the dashboard is read by someone else

    health = api.get("/api/dashboard/overview/").json()["ingestion"]

    assert health["open_failures_24h"] == 1
    assert [r["id"] for r in health["recent_failures"]] == [real.pk]
    assert health["reviewed_failures_24h"] == 1
    assert [r["id"] for r in health["reviewed_failures"]] == [reviewed.pk]
    assert health["reviewed_failures"][0]["acknowledged_by"] == "ADMIN"
    assert health["reviewed_failures"][0]["acknowledgement_note"] == "Development test"
    assert health["by_status_24h"]["FAILED"] == 1 and health["by_status_24h"]["PARTIAL"] == 1  # all kept
    assert health["can_acknowledge"] is True


def test_coordinators_see_the_card_but_cannot_acknowledge(api, login_as):
    login_as("COORDINATOR")
    make_run()
    health = api.get("/api/dashboard/overview/").json()["ingestion"]
    assert health["open_failures_24h"] == 1
    assert health["can_acknowledge"] is False
