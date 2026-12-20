"""The clean-up half of e2e_mobile: it deletes only the mobile test citizen and their data.
All people and reports here are made up (SIMULATED)."""
import pytest
from django.core.management import CommandError, call_command

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.notifications.models import Device, ReportNotification
from apps.reports.management.commands.e2e_mobile import MOBILE_NAME
from apps.reports.models import HazardReport

from .conftest import upload

pytestmark = pytest.mark.django_db


def test_cleanup_deletes_the_mobile_test_citizen_and_everything_they_made(make_report, citizen, ward_a):
    mobile = User.objects.create_user("9800000096", "Test-pass-4821", full_name=MOBILE_NAME, role="CITIZEN")
    report = make_report(status="VERIFIED", reporter=mobile, photos=[upload()], is_simulated=True)
    device = Device.objects.create(push_id="fid-mobile-test-000001", platform="ANDROID", user=mobile)
    ReportNotification.objects.create(report=report, device=device, report_status="VERIFIED")
    other = make_report(reporter=citizen)  # someone else's report stays

    call_command("e2e_mobile", "cleanup", "--phone", "9800000096")

    assert not User.objects.filter(phone="9800000096").exists()
    assert list(HazardReport.objects.all()) == [other]
    assert not ReportNotification.objects.exists()
    device.refresh_from_db()
    assert device.user is None and device.is_active  # the phone itself keeps its alerts
    assert not AuditLog.objects.filter(target_id=str(report.pk), target_type="reports.HazardReport").exists()
    assert AuditLog.objects.filter(action="e2e.mobile_cleanup").exists()


def test_cleanup_refuses_any_other_account(citizen):
    with pytest.raises(CommandError, match="not the mobile test account"):
        call_command("e2e_mobile", "cleanup", "--phone", citizen.phone)
    assert User.objects.filter(pk=citizen.pk).exists()


def test_cleanup_without_the_account_does_nothing(db, capsys):
    call_command("e2e_mobile", "cleanup", "--phone", "9800000096")
    assert "nothing to clean up" in capsys.readouterr().out
