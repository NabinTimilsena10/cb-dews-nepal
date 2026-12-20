"""The report rules (services.py): ward lookup, status changes, notes, duplicates, the
duplicate-hint query and drafts made from verified reports. All data is SIMULATED."""
import os
from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.alerts import services as alert_services
from apps.alerts.models import Alert
from apps.audit.models import AuditLog
from apps.reports import services
from apps.reports.models import HazardReport, ReportPhoto, delete_reports
from apps.reports.services import ReportError

from .conftest import INSIDE, OUTSIDE, north_of, upload

pytestmark = pytest.mark.django_db


def actions(report):
    return list(AuditLog.objects.filter(target_type="reports.HazardReport", target_id=str(report.pk))
                .order_by("id").values_list("action", flat=True))


# --- Submitting ---


def test_ward_is_set_from_the_location(make_report, ward_a):
    assert make_report().ward == ward_a


def test_report_outside_the_pilot_wards_is_accepted_without_a_ward(make_report):
    report = make_report(place=OUTSIDE)
    assert report.ward is None
    assert report.status == "SUBMITTED"


def test_non_pilot_ward_does_not_count(make_report, ward_a):
    ward_a.is_pilot = False
    ward_a.save()
    assert make_report().ward is None


def test_photos_are_saved_cleaned(make_report):
    report = make_report(photos=[upload(), upload()])
    assert report.photos.count() == 2
    photo = report.photos.first()
    assert photo.image.name.endswith(".jpg") and "photo" not in photo.image.name  # random name
    with photo.image.open("rb") as f:
        assert b"Exif" not in f.read()


def test_one_bad_photo_means_nothing_is_saved(citizen, ward_a):
    data = {"hazard_type": "FLOOD", **INSIDE}
    with pytest.raises(ReportError, match="not a valid"):
        services.submit_report(citizen, data, [upload(), upload(b"not an image")])
    assert not HazardReport.objects.exists() and not ReportPhoto.objects.exists()


def test_at_most_three_photos(citizen, ward_a):
    with pytest.raises(ReportError, match="At most 3"):
        services.submit_report(citizen, {"hazard_type": "FLOOD", **INSIDE}, [upload()] * 4)


def test_test_accounts_always_make_simulated_reports(make_report, citizen):
    assert make_report().is_simulated is False
    assert make_report(is_simulated=True).is_simulated is True
    citizen.is_test_account = True
    citizen.save()
    assert make_report().is_simulated is True


def test_submit_is_audit_logged(make_report):
    assert actions(make_report()) == ["report.submit"]


# --- Status rules ---


def test_full_review_path_is_logged(make_report, officer):
    report = make_report()
    report = services.start_review(report, officer)
    assert (report.status, report.reviewed_by) == ("UNDER_REVIEW", officer)
    report = services.verify_report(report, officer, "Seen on site.")
    assert (report.status, report.review_note) == ("VERIFIED", "Seen on site.")
    assert report.reviewed_at is not None
    assert actions(report) == ["report.submit", "report.start_review", "report.verify"]


@pytest.mark.parametrize("decide", [
    lambda r, u: services.verify_report(r, u, ""),
    lambda r, u: services.reject_report(r, u, "No."),
])
def test_cannot_decide_before_review_starts(make_report, officer, decide):
    with pytest.raises(ReportError, match="cannot go from SUBMITTED"):
        decide(make_report(), officer)


@pytest.mark.parametrize("final", ["VERIFIED", "REJECTED"])
def test_decisions_are_final(make_report, officer, final):
    report = make_report(final)
    for change in (services.start_review, lambda r, u: services.verify_report(r, u, ""),
                   lambda r, u: services.reject_report(r, u, "x")):
        with pytest.raises(ReportError, match=f"cannot go from {final}"):
            change(report, officer)


@pytest.mark.parametrize("note", ["", "   ", None])
def test_reject_needs_a_note(make_report, officer, note):
    report = make_report("UNDER_REVIEW")
    with pytest.raises(ReportError, match="note is required"):
        services.reject_report(report, officer, note)
    report.refresh_from_db()
    assert report.status == "UNDER_REVIEW"


def test_reject_is_logged_with_the_note(make_report, officer):
    report = services.reject_report(make_report("UNDER_REVIEW"), officer, "Old photo from 2021.")
    assert report.status == "REJECTED"
    entry = AuditLog.objects.get(action="report.reject")
    assert entry.details["note"] == "Old photo from 2021." and entry.actor == officer


def test_mark_duplicate(make_report, officer):
    original = make_report()
    copy = services.mark_duplicate(make_report("UNDER_REVIEW"), officer, "Same flood.", original)
    assert (copy.status, copy.duplicate_of) == ("DUPLICATE", original)
    assert AuditLog.objects.get(action="report.duplicate").details["duplicate_of"] == original.pk


@pytest.mark.parametrize("note, has_original, message", [
    ("", True, "note is required"),
    ("Same.", False, "Choose the report"),
])
def test_duplicate_needs_a_note_and_the_original(make_report, officer, note, has_original, message):
    original = make_report() if has_original else None
    with pytest.raises(ReportError, match=message):
        services.mark_duplicate(make_report("UNDER_REVIEW"), officer, note, original)


def test_report_cannot_duplicate_itself_or_a_duplicate(make_report, officer):
    report = make_report("UNDER_REVIEW")
    with pytest.raises(ReportError, match="itself"):
        services.mark_duplicate(report, officer, "x", report)
    original = make_report()
    copy = make_report("DUPLICATE", duplicate_of=original)
    with pytest.raises(ReportError, match="Choose that one instead"):
        services.mark_duplicate(report, officer, "x", copy)


def test_database_refuses_a_duplicate_without_original(make_report):
    report = make_report()
    with pytest.raises(IntegrityError), transaction.atomic():
        HazardReport.objects.filter(pk=report.pk).update(status="DUPLICATE")


def test_allowed_actions(make_report, officer):
    coordinator = User.objects.create_user("9866666666", "Test-pass-4821", full_name="Coord", role="COORDINATOR")
    assert services.allowed_actions(make_report(), officer) == ["start_review"]
    assert services.allowed_actions(make_report(), coordinator) == []  # read-only
    assert services.allowed_actions(make_report("UNDER_REVIEW"), officer) == ["verify", "reject", "duplicate"]
    assert services.allowed_actions(make_report("VERIFIED"), officer) == ["create_alert", "withdraw"]
    assert services.allowed_actions(make_report("VERIFIED", place=OUTSIDE), officer) == ["withdraw"]
    assert services.allowed_actions(make_report("VERIFIED"), coordinator) == []
    assert services.allowed_actions(make_report("REJECTED"), officer) == []


# --- Withdrawing a verification made by mistake ---


def test_withdraw_takes_back_a_verification(make_report, officer):
    report = make_report("VERIFIED", place=OUTSIDE)
    report.reporter_message = "Help is on the way."  # written for the verification
    report.save(update_fields=["reporter_message"])

    report = services.withdraw_verification(report, officer, "Developer test, not a real hazard")

    assert (report.status, report.review_note, report.reviewed_by) == (
        "REJECTED", "Developer test, not a real hazard", officer)
    assert report.reporter_message == ""  # the old reply no longer fits
    # The whole history is kept; the withdrawal is one more entry.
    assert actions(report) == ["report.submit", "report.start_review", "report.verify", "report.withdraw"]
    entry = AuditLog.objects.get(action="report.withdraw")
    assert entry.actor == officer
    assert entry.details == {"from": "VERIFIED", "to": "REJECTED", "note": "Developer test, not a real hazard",
                             "reporter_message": ""}


def test_withdraw_can_send_a_new_message_to_the_reporter(make_report, officer):
    report = services.withdraw_verification(make_report("VERIFIED"), officer, "Mistake.", "Sorry, this was verified by mistake.")
    assert report.reporter_message == "Sorry, this was verified by mistake."


@pytest.mark.parametrize("note", ["", "   ", None])
def test_withdraw_needs_a_note(make_report, officer, note):
    report = make_report("VERIFIED")
    with pytest.raises(ReportError, match="note is required"):
        services.withdraw_verification(report, officer, note)
    report.refresh_from_db()
    assert report.status == "VERIFIED"


@pytest.mark.parametrize("status", ["SUBMITTED", "UNDER_REVIEW", "REJECTED"])
def test_only_verified_reports_can_be_withdrawn(make_report, officer, status):
    with pytest.raises(ReportError, match=f"cannot go from {status} to REJECTED"):
        services.withdraw_verification(make_report(status), officer, "x")


def test_withdraw_waits_until_the_alert_made_from_it_is_cancelled(make_report, officer):
    report = make_report("VERIFIED")
    alert = services.create_draft_alert(report, officer)
    report.refresh_from_db()
    assert services.allowed_actions(report, officer) == []
    with pytest.raises(ReportError, match=f"Alert #{alert.pk} was made from this report"):
        services.withdraw_verification(report, officer, "Mistake.")

    alert_services.cancel_alert(alert, officer, "Report verified by mistake.")
    report.refresh_from_db()
    assert services.allowed_actions(report, officer) == ["create_alert", "withdraw"]
    assert services.withdraw_verification(report, officer, "Mistake.").status == "REJECTED"


def test_the_normal_review_still_treats_verified_as_final(make_report, officer):
    # Only withdraw_verification may leave VERIFIED; reject_report still may not.
    with pytest.raises(ReportError, match="cannot go from VERIFIED"):
        services.reject_report(make_report("VERIFIED"), officer, "No.")


# --- Duplicate hints (PostGIS distance query) ---


def test_duplicate_hints_same_hazard_within_300_m_and_6_hours(make_report):
    now = timezone.now()
    report = make_report(observed_at=now)
    near = make_report(place=north_of(INSIDE, 200), observed_at=now - timedelta(hours=2))
    very_near = make_report(place=north_of(INSIDE, 50), observed_at=now - timedelta(hours=5))
    make_report(place=north_of(INSIDE, 400), observed_at=now)  # too far
    make_report(place=north_of(INSIDE, 100), observed_at=now - timedelta(hours=7))  # too long ago
    make_report(place=north_of(INSIDE, 100), hazard_type="LANDSLIDE", observed_at=now)  # other hazard

    hints = list(services.duplicate_hints(report))
    assert hints == [very_near, near]  # nearest first, the report itself never included
    assert hints[0].distance.m == pytest.approx(50, abs=2)
    assert hints[1].distance.m == pytest.approx(200, abs=3)


def test_duplicate_hints_look_both_ways_in_time(make_report):
    """A report reviewed later also finds a report sent a little after it."""
    now = timezone.now()
    older = make_report(observed_at=now - timedelta(hours=3))
    newer = make_report(place=north_of(INSIDE, 100), observed_at=now)
    assert list(services.duplicate_hints(older)) == [newer]


# --- Draft alert from a verified report ---


def test_community_draft_from_a_verified_report(make_report, officer, ward_a):
    report = make_report("VERIFIED", hazard_type="LANDSLIDE")
    alert = services.create_draft_alert(report, officer)

    assert alert.status == "DRAFT"  # never published automatically (D5)
    assert alert.source_type == "COMMUNITY"
    assert alert.created_by == officer
    assert list(alert.wards.all()) == [ward_a]
    assert alert.hazard == "LANDSLIDE"
    assert "verified" in alert.message_en and "पुष्टि" in alert.message_ne
    assert ward_a.name_en in alert.title_en and ward_a.name_ne in alert.title_ne
    assert "Water over the road" not in alert.message_en  # the citizen's words are not copied
    assert alert.expires_at > timezone.now()
    report.refresh_from_db()
    assert report.alert == alert
    assert list(alert.source_reports.all()) == [report]
    assert actions(report)[-1] == "report.create_alert"
    assert AuditLog.objects.filter(action="alert.create", target_id=str(alert.pk)).exists()


def test_simulated_report_makes_a_simulated_draft(make_report, officer):
    alert = services.create_draft_alert(make_report("VERIFIED", is_simulated=True), officer)
    assert alert.source_type == "SIMULATED"
    assert alert.title_en.startswith("[SIMULATED]")


def test_road_blocked_becomes_an_other_hazard_alert(make_report, officer):
    alert = services.create_draft_alert(make_report("VERIFIED", hazard_type="ROAD_BLOCKED"), officer)
    assert alert.hazard == "OTHER"
    assert "blocked road" in alert.title_en


@pytest.mark.parametrize("status", ["SUBMITTED", "UNDER_REVIEW", "REJECTED"])
def test_only_verified_reports_become_alerts(make_report, officer, status):
    with pytest.raises(ReportError, match="Only VERIFIED"):
        services.create_draft_alert(make_report(status), officer)
    assert not Alert.objects.exists()


def test_no_alert_for_a_report_outside_the_pilot_wards(make_report, officer):
    with pytest.raises(ReportError, match="outside the pilot wards"):
        services.create_draft_alert(make_report("VERIFIED", place=OUTSIDE), officer)


def test_one_open_alert_per_report_but_a_new_one_after_cancelling(make_report, officer):
    report = make_report("VERIFIED")
    first = services.create_draft_alert(report, officer)
    with pytest.raises(ReportError, match=f"Alert #{first.pk} was already made"):
        services.create_draft_alert(report, officer)
    alert_services.cancel_alert(first, officer, "Wrong severity (test).")
    second = services.create_draft_alert(report, officer)
    assert second.pk != first.pk


# --- Clean-up of test data ---


def test_delete_reports_removes_photo_files_and_duplicates(make_report):
    original = make_report(photos=[upload()])
    copy = make_report("DUPLICATE", duplicate_of=original)
    photo = original.photos.get()
    paths = [photo.image.path, photo.thumbnail.path]
    delete_reports(HazardReport.objects.filter(pk__in=[original.pk, copy.pk]))
    assert not HazardReport.objects.exists() and not ReportPhoto.objects.exists()

    assert not any(os.path.exists(p) for p in paths)
