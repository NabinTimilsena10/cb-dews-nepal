"""uat_setup and uat_reset: the SIMULATED scenario for user acceptance tests, and removing it.
All wards, accounts and numbers here are made up."""
from io import StringIO

import pytest
from django.contrib.gis.geos import Point
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.models import User
from apps.alerts import services, uat
from apps.alerts.models import Alert
from apps.alerts.tests.conftest import alert_data
from apps.geo.models import EvacuationCentre
from apps.monitoring.models import MonitoringPoint, Reading
from apps.notifications.models import Device
from apps.reports import services as report_services
from apps.reports.demo import demo_photo
from apps.reports.models import HazardReport
from apps.risk.models import RiskAssessment
from conftest import make_ward

pytestmark = pytest.mark.django_db


@pytest.fixture
def ward9(settings):
    settings.DEBUG = True
    ward = make_ward(9, 83.970, 28.200, 83.980, 28.210)
    MonitoringPoint.objects.create(name="Point in ward 9", location=Point(83.975, 28.205, srid=4326))
    return ward


def run(command, *args):
    out = StringIO()
    call_command(command, *args, stdout=out)
    return out.getvalue()


def test_setup_creates_the_whole_scenario(ward9):
    r = uat.setup_scenario(participants=3)

    prepared = r["prepared"]
    assert prepared.status == "APPROVED" and prepared.source_type == "SIMULATED"
    assert (prepared.hazard, prepared.severity) == ("FLOOD", "HIGH")
    assert list(prepared.wards.all()) == [ward9] and "NOT REAL" in prepared.title_en

    auto = r["auto"]  # made by the real risk engine from SIMULATED rain, never published (D5)
    assert auto.status == "DRAFT" and auto.created_by is None and auto.source_type == "SIMULATED"
    assert auto.hazard == "LANDSLIDE" and auto.severity == "HIGH"  # the open flood alert blocks a flood draft
    assert RiskAssessment.objects.get(alert=auto).data_source == "SIMULATED"

    report = r["report"]
    assert report.status == "SUBMITTED" and report.is_simulated and report.ward == ward9
    assert report.photos.count() == 1

    centre = r["centre"]
    assert centre.data_source == "SIMULATED" and centre.ward == ward9 and "[DEMO]" in centre.name_en

    officer = r["officer"]
    assert officer.role == "AUTHORITY" and officer.is_test_account
    assert officer.check_password(r["officer_password"])
    assert [p.full_name for p in r["participants"]] == [f"UAT Participant P0{n} (TEST)" for n in (1, 2, 3)]
    assert all(p.is_test_account and p.check_password(r["participant_password"]) for p in r["participants"])
    assert not User.objects.get(phone=uat.REPORTER[0]).has_usable_password()


def test_second_run_replaces_what_the_last_session_used(ward9):
    first = uat.setup_scenario(participants=2)
    officer = first["officer"]
    services.publish_alert(first["prepared"], officer)
    services.publish_alert(services.approve_alert(first["auto"], officer), officer)
    report_services.verify_report(report_services.start_review(first["report"], officer), officer)
    manual = services.create_alert(officer, alert_data(ward9, hazard="HEAVY_RAIN", severity="MODERATE"))

    second = uat.setup_scenario(participants=2)

    assert sorted(second["cancelled"]) == sorted([first["prepared"].pk, first["auto"].pk, manual.pk])
    assert Alert.objects.get(pk=first["prepared"].pk).status == "CANCELLED"
    assert second["prepared"].pk != first["prepared"].pk and second["prepared"].status == "APPROVED"
    assert second["auto"].pk != first["auto"].pk and second["auto"].status == "DRAFT"
    assert second["report"].pk != first["report"].pk and second["report"].status == "SUBMITTED"
    assert second["centre"].pk == first["centre"].pk
    assert "officer_password" not in second and "participant_password" not in second


def test_second_run_keeps_unused_items(ward9):
    first = uat.setup_scenario(participants=1)
    second = uat.setup_scenario(participants=1)
    assert second["cancelled"] == []
    assert (second["prepared"].pk, second["auto"].pk, second["report"].pk) == (
        first["prepared"].pk, first["auto"].pk, first["report"].pk)


def test_reset_removes_uat_data_and_keeps_real_data(ward9):
    real_user = User.objects.create_user("9833333333", "Test-pass-4821", full_name="Real Officer", role="AUTHORITY")
    real_alert = services.create_alert(real_user, alert_data(ward9, source_type="ADMIN"))
    r = uat.setup_scenario(participants=2)
    participant = r["participants"][0]
    photo = SimpleUploadedFile("p.jpg", demo_photo(), content_type="image/jpeg")
    own = report_services.submit_report(participant, {
        "hazard_type": "FLOOD", "description": "practice", "latitude": 28.205, "longitude": 83.975,
    }, [photo])
    assert own.is_simulated  # a test account's report is always SIMULATED
    phone = Device.objects.create(push_id="test-push-id", platform="ANDROID", user=participant)

    counts = uat.reset()

    assert counts["accounts"] == 4 and counts["reports"] == 2 and counts["centres"] == 1
    assert not uat.uat_accounts().exists()
    assert not HazardReport.objects.exists()
    assert list(Alert.objects.all()) == [real_alert]
    assert not EvacuationCentre.objects.exists()
    assert not Reading.objects.filter(source="SIMULATED").exists()
    assert not RiskAssessment.objects.filter(data_source="SIMULATED").exists()
    phone.refresh_from_db()
    assert phone.user is None  # the test phone keeps its push registration
    assert User.objects.filter(pk=real_user.pk).exists()


def test_reset_keep_accounts_and_dry_run(ward9):
    uat.setup_scenario(participants=1)
    output = run("uat_reset")
    assert "would delete 3 accounts" in output and "Nothing deleted" in output
    assert Alert.objects.count() == 2

    run("uat_reset", "--confirm", "--keep-accounts")
    assert uat.uat_accounts().count() == 3 and not Alert.objects.exists()


def test_reset_stops_when_a_uat_account_reviewed_a_real_report(ward9):
    r = uat.setup_scenario(participants=1)
    real = User.objects.create_user("9833333333", None, full_name="Real Citizen")
    report = report_services.submit_report(real, {"hazard_type": "FLOOD", "latitude": 28.205, "longitude": 83.975})
    report_services.start_review(report, r["officer"])
    with pytest.raises(CommandError, match=f"report #{report.pk}"):
        uat.reset()
    assert uat.uat_accounts().count() == 3  # nothing deleted


def test_refuses_a_real_account_with_a_uat_number(ward9):
    User.objects.create_user(uat.OFFICER[0], "Test-pass-4821", full_name="Someone Real", role="AUTHORITY")
    with pytest.raises(CommandError, match="is not the UAT account"):
        uat.setup_scenario()
    assert not Alert.objects.exists()


def test_refuses_without_debug(ward9, settings):
    settings.DEBUG = False
    with pytest.raises(CommandError, match="DEBUG"):
        uat.setup_scenario()
    with pytest.raises(CommandError, match="DEBUG"):
        run("uat_reset", "--confirm")


def test_command_prints_logins(ward9):
    output = run("uat_setup", "--participants", "2")
    assert "9800000090  password: " in output and "9800000101 (P01) to 9800000102 (P02)" in output
    assert "(password unchanged)" in run("uat_setup", "--participants", "2")
