"""Telling the reporter by push when their report is decided (VERIFIED, REJECTED, DUPLICATE),
and the reporter_message that staff can write for them. Firebase is replaced by FakeFCM.
Every person, phone and report here is made up (SIMULATED)."""
from unittest import mock

import pytest
from firebase_admin import messaging

from apps.notifications import services as push_services
from apps.notifications.models import ReportNotification
from apps.notifications.tests.conftest import fake_fcm, make_device  # noqa: F401 (fake_fcm is a fixture)
from apps.reports import services

pytestmark = pytest.mark.django_db


def own_device(user, push_id="fid-reporter-000000001", language="en", **fields):
    device = make_device(push_id, [], language=language, **fields)
    device.user = user
    device.save()
    return device


def test_verified_report_is_pushed_to_the_reporters_own_devices_only(fake_fcm, make_report, citizen, other_citizen):
    own_device(citizen, "fid-reporter-000000001")
    own_device(citizen, "fid-reporter-000000002", language="ne")
    own_device(other_citizen, "fid-someone-else-00003")
    make_device("fid-anonymous-0000004", [])  # no account
    own_device(citizen, "fid-switched-off-0005", is_active=False)
    report = make_report(status="VERIFIED")

    assert push_services.deliver_report_push(report.pk) == 0
    assert sorted(fake_fcm.targets()) == ["fid-reporter-000000001", "fid-reporter-000000002"]
    rows = ReportNotification.objects.filter(report=report)
    assert {(r.report_status, r.channel, r.status) for r in rows} == {("VERIFIED", "PUSH", "SENT")}
    assert all(r.provider_ref and r.attempts == 1 and r.sent_at for r in rows)


@pytest.mark.parametrize(
    "status, language, title, body",
    [
        ("VERIFIED", "en", "Your report was verified", "Thank you. The authority checked your report #{id} and confirmed it."),
        ("REJECTED", "ne", "तपाईंको सूचना स्वीकार गरिएन", "अधिकारीले तपाईंको सूचना #{id} जाँच गर्नुभयो तर पुष्टि गर्न सकेनन्।"),
        ("DUPLICATE", "en", "Your report was already reported",
         "Your report #{id} is about the same event as an earlier report. Thank you."),
    ],
)
def test_message_text_is_bilingual_and_opens_the_report(fake_fcm, make_report, citizen, status, language, title, body):
    own_device(citizen, language=language)
    original = make_report(status="VERIFIED") if status == "DUPLICATE" else None
    fake_fcm.sent.clear()
    report = make_report(status=status, duplicate_of=original)
    push_services.deliver_report_push(report.pk)

    message = next(m for m in fake_fcm.sent if m.data["report_id"] == str(report.pk))
    assert message.notification.title == title
    assert message.notification.body == body.format(id=report.pk)
    # The app opens the report from these; no description, photo or location is ever sent.
    assert message.data == {"type": "report_status", "report_id": str(report.pk), "status": status}
    assert message.android.notification.channel_id == "report_updates"


def test_reporter_message_is_the_body_and_the_staff_note_is_never_sent(fake_fcm, make_report, citizen, officer):
    own_device(citizen)
    report = services.start_review(make_report(), officer)
    services.reject_report(report, officer, "Internal: photo looks old (staff only).", "  Please send a new photo.  ")
    report.refresh_from_db()
    assert report.reporter_message == "Please send a new photo."
    push_services.deliver_report_push(report.pk)

    [message] = fake_fcm.sent
    assert message.notification.body == "Please send a new photo."
    assert "Internal" not in str(message.notification.body) + str(message.data)


def test_simulated_report_push_is_labelled_demo(fake_fcm, make_report, citizen):
    own_device(citizen)
    report = make_report(status="VERIFIED", is_simulated=True)
    push_services.deliver_report_push(report.pk)
    assert fake_fcm.sent[0].notification.title == "[DEMO] Your report was verified"


def test_nothing_is_sent_for_a_report_still_under_review(fake_fcm, make_report, citizen):
    own_device(citizen)
    report = make_report(status="UNDER_REVIEW")
    assert push_services.deliver_report_push(report.pk) == 0
    assert fake_fcm.sent == [] and not ReportNotification.objects.exists()


def test_running_twice_sends_once(fake_fcm, make_report, citizen):
    own_device(citizen)
    report = make_report(status="VERIFIED")
    push_services.deliver_report_push(report.pk)
    push_services.deliver_report_push(report.pk)
    assert len(fake_fcm.sent) == 1 and ReportNotification.objects.count() == 1


def test_temporary_error_stays_queued_then_fails_on_last_try(fake_fcm, make_report, citizen):
    from firebase_admin import exceptions

    own_device(citizen)
    fake_fcm.errors["fid-reporter-000000001"] = exceptions.UnavailableError("busy")
    report = make_report(status="VERIFIED")

    assert push_services.deliver_report_push(report.pk) == 1
    assert ReportNotification.objects.get().status == "QUEUED"
    assert push_services.deliver_report_push(report.pk, last_try=True) == 0
    row = ReportNotification.objects.get()
    assert row.status == "FAILED" and row.attempts == 2 and "Gave up" in row.error


def test_dead_push_id_switches_the_device_off(fake_fcm, make_report, citizen):
    device = own_device(citizen)
    fake_fcm.errors[device.push_id] = messaging.UnregisteredError("gone")
    push_services.deliver_report_push(make_report(status="VERIFIED").pk)
    device.refresh_from_db()
    assert not device.is_active and ReportNotification.objects.get().status == "FAILED"


def test_without_firebase_the_reason_is_recorded(make_report, citizen, settings):
    own_device(citizen)
    settings.FIREBASE_CREDENTIALS_FILE = ""
    with mock.patch("firebase_admin.get_app", side_effect=ValueError):
        push_services.deliver_report_push(make_report(status="VERIFIED").pk)
    row = ReportNotification.objects.get()
    assert row.status == "FAILED" and "FIREBASE_CREDENTIALS_FILE" in row.error


@pytest.mark.parametrize("final", ["VERIFIED", "REJECTED", "DUPLICATE"])
def test_deciding_a_report_queues_the_push_after_commit(make_report, officer, final, django_capture_on_commit_callbacks):
    original = make_report(status="VERIFIED")
    report = services.start_review(make_report(), officer)
    with mock.patch("apps.reports.services.send_report_status_push.delay") as delay:
        with django_capture_on_commit_callbacks(execute=True):
            if final == "VERIFIED":
                services.verify_report(report, officer)
            elif final == "REJECTED":
                services.reject_report(report, officer, "Not a hazard (test).")
            else:
                services.mark_duplicate(report, officer, "Same (test).", original)
    delay.assert_called_once_with(report.pk)


def test_starting_review_does_not_queue_a_push(make_report, officer, django_capture_on_commit_callbacks):
    report = make_report()
    with mock.patch("apps.reports.services.send_report_status_push.delay") as delay:
        with django_capture_on_commit_callbacks(execute=True):
            services.start_review(report, officer)
    delay.assert_not_called()


# --- API ---


def test_staff_can_send_a_reporter_message_and_the_reporter_sees_it(api, login_as, make_report, citizen):
    report = make_report(status="UNDER_REVIEW")
    login_as("AUTHORITY")
    body = api.post(
        f"/api/reports/{report.pk}/reject/",
        {"note": "Staff only: duplicate of a phone call.", "reporter_message": "We could not confirm this."},
        format="json",
    ).json()
    assert body["report"]["reporter_message"] == "We could not confirm this."

    api.force_authenticate(citizen)
    [mine] = api.get("/api/reports/mine/").json()
    assert mine["status"] == "REJECTED" and mine["reporter_message"] == "We could not confirm this."
    assert mine["reviewed_at"] is not None
    assert "review_note" not in mine and "Staff only" not in str(mine)


def test_reporter_message_is_optional_and_limited(api, login_as, make_report):
    report = make_report(status="UNDER_REVIEW")
    login_as("AUTHORITY")
    assert api.post(f"/api/reports/{report.pk}/verify/", {"reporter_message": "x" * 501}, format="json").status_code == 400
    assert api.post(f"/api/reports/{report.pk}/verify/", {}, format="json").json()["report"]["reporter_message"] == ""


def test_unlink_on_logout_stops_report_pushes_but_keeps_alerts(api, make_report, citizen, other_citizen, fake_fcm):
    mine = own_device(citizen, "fid-reporter-000000001")
    theirs = own_device(other_citizen, "fid-someone-else-00003")
    api.force_authenticate(citizen)
    assert api.post("/api/devices/unlink/", {"push_id": mine.push_id}, format="json").status_code == 204
    assert api.post("/api/devices/unlink/", {"push_id": theirs.push_id}, format="json").status_code == 204  # not theirs: ignored
    mine.refresh_from_db()
    theirs.refresh_from_db()
    assert mine.user is None and mine.is_active  # still gets alerts
    assert theirs.user == other_citizen

    push_services.deliver_report_push(make_report(status="VERIFIED").pk)
    assert fake_fcm.sent == []


def test_unlink_needs_a_login(api):
    assert api.post("/api/devices/unlink/", {"push_id": "fid-reporter-000000001"}, format="json").status_code == 401
