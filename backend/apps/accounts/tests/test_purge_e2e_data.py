"""purge_e2e_data: deletes only what the automated test accounts made, and only in development.

All accounts, alerts and devices here are made up (SIMULATED)."""
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.models import User
from apps.alerts import services
from apps.alerts.models import Alert
from apps.alerts.tests.conftest import alert_data
from apps.audit.models import AuditLog
from apps.notifications.models import AlertDelivery
from apps.notifications.tests.conftest import make_device

pytestmark = pytest.mark.django_db


@pytest.fixture
def people(db):
    tester = User.objects.create_user(
        "9800000099", "Test-pass-4821", full_name="E2E Test Staff (SIMULATED)", role="AUTHORITY",
        is_test_account=True,
    )
    officer = User.objects.create_user("9811111111", "Test-pass-4821", full_name="Real Officer", role="AUTHORITY")
    return tester, officer


@pytest.fixture
def data(people, ward_a):
    """A test-run alert with a delivery, a real officer's alert with a delivery, and an engine draft
    that the test account cancelled."""
    tester, officer = people
    device = make_device("push-1", [ward_a])
    test_alert = services.create_alert(tester, alert_data(ward_a, title_en="Test run"))
    real_alert = services.create_alert(officer, alert_data(ward_a, title_en="Real"))
    engine_draft = services.create_alert(officer, alert_data(ward_a, title_en="Engine"))
    Alert.objects.filter(pk=engine_draft.pk).update(created_by=None)
    engine_draft.refresh_from_db()
    services.cancel_alert(engine_draft, tester, "Test clean-up")
    test_delivery = AlertDelivery.objects.create(alert=test_alert, device=device, channel="PUSH")
    real_delivery = AlertDelivery.objects.create(alert=real_alert, device=device, channel="PUSH")
    return {
        "tester": tester, "officer": officer, "test_alert": test_alert, "real_alert": real_alert,
        "engine_draft": engine_draft, "test_delivery": test_delivery, "real_delivery": real_delivery,
    }


def test_refuses_to_run_when_debug_is_off(settings, data):
    settings.DEBUG = False
    with pytest.raises(CommandError, match="DEBUG"):
        call_command("purge_e2e_data", "--confirm")
    assert Alert.objects.filter(pk=data["test_alert"].pk).exists()
    assert AlertDelivery.objects.count() == 2


def test_without_confirm_it_only_reports(settings, data, capsys):
    settings.DEBUG = True
    audit_before = AuditLog.objects.count()
    call_command("purge_e2e_data")
    out = capsys.readouterr().out
    assert "would delete 1 alerts" in out and "Nothing deleted" in out
    assert Alert.objects.count() == 3
    assert AuditLog.objects.count() == audit_before


def test_deletes_only_what_the_test_account_made(settings, data):
    settings.DEBUG = True
    tester, officer = data["tester"], data["officer"]
    officer_entries = set(AuditLog.objects.filter(actor=officer).values_list("pk", flat=True))
    assert AuditLog.objects.filter(actor=tester).exists()

    call_command("purge_e2e_data", "--confirm")

    # The test run's alert and its delivery are gone.
    assert not Alert.objects.filter(pk=data["test_alert"].pk).exists()
    assert not AlertDelivery.objects.filter(pk=data["test_delivery"].pk).exists()
    # Everyone else's alerts stay, including the engine draft the test account cancelled.
    assert set(Alert.objects.values_list("title_en", flat=True)) == {"Real", "Engine"}
    assert AlertDelivery.objects.filter(pk=data["real_delivery"].pk).exists()
    # Audit: the test account's entries and entries about its alert are gone; the officer's stay.
    assert not AuditLog.objects.filter(actor=tester).exists()
    assert not AuditLog.objects.filter(target_type="alerts.Alert", target_id=str(data["test_alert"].pk)).exists()
    assert set(AuditLog.objects.filter(actor=officer).values_list("pk", flat=True)) == officer_entries
    # The accounts themselves stay, and the purge is recorded.
    assert User.objects.filter(pk__in=[tester.pk, officer.pk]).count() == 2
    purge = AuditLog.objects.get(action="e2e.purge")
    assert purge.actor is None
    assert (purge.details["alerts"], purge.details["deliveries"]) == (1, 1)


def test_ignores_a_superuser_even_if_flagged(settings, people, ward_a):
    settings.DEBUG = True
    admin = User.objects.create_superuser("9800000011", "Test-pass-4821", full_name="Admin", role="ADMIN")
    User.objects.filter(pk=admin.pk).update(is_test_account=True)
    services.create_alert(admin, alert_data(ward_a))

    call_command("purge_e2e_data", "--confirm")

    assert Alert.objects.filter(created_by=admin).count() == 1


def test_deletes_test_reports_with_their_photo_files_but_keeps_real_reports(settings, people, ward_a):
    import os

    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.reports import services as report_services
    from apps.reports.demo import demo_photo
    from apps.reports.models import HazardReport

    settings.DEBUG = True
    tester, officer = people
    test_citizen = User.objects.create_user("9800000098", "Test-pass-4821", full_name="E2E Test Citizen (SIMULATED)",
                                            is_test_account=True)
    real_citizen = User.objects.create_user("9833333333", "Test-pass-4821", full_name="Real Citizen")
    place = {"hazard_type": "FLOOD", "latitude": 28.205, "longitude": 83.975}
    photo = SimpleUploadedFile("p.jpg", demo_photo(), content_type="image/jpeg")
    test_report = report_services.submit_report(test_citizen, place, [photo])
    report_services.start_review(test_report, tester)
    real_report = report_services.submit_report(real_citizen, place)
    files = [test_report.photos.get().image.path, test_report.photos.get().thumbnail.path]

    call_command("purge_e2e_data", "--confirm")

    assert list(HazardReport.objects.all()) == [real_report]
    assert not any(os.path.exists(f) for f in files)
    assert not AuditLog.objects.filter(target_type="reports.HazardReport", target_id=str(test_report.pk)).exists()
    assert AuditLog.objects.filter(target_type="reports.HazardReport", target_id=str(real_report.pk)).exists()
    assert AuditLog.objects.get(action="e2e.purge").details["reports"] == 1
