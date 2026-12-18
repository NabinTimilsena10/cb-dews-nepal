"""The alert status rules in services.py, tested without the API."""
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.alerts import services
from apps.alerts.models import Alert
from apps.audit.models import AuditLog

from .conftest import alert_data

pytestmark = pytest.mark.django_db


def test_new_alert_is_always_a_draft(officer, ward_a):
    alert = services.create_alert(officer, alert_data(ward_a))
    assert alert.status == "DRAFT"
    assert alert.created_by == officer
    assert list(alert.wards.all()) == [ward_a]


def test_full_happy_path(make_alert, officer):
    alert = make_alert()
    alert = services.approve_alert(alert, officer)
    assert (alert.status, alert.approved_by, alert.approved_at is not None) == ("APPROVED", officer, True)
    alert = services.publish_alert(alert, officer)
    assert alert.status == "PUBLISHED" and alert.published_at is not None and alert.is_active
    alert = services.cancel_alert(alert, officer, "River level fell")
    assert alert.status == "CANCELLED" and alert.cancelled_reason == "River level fell"


@pytest.mark.parametrize("start", ["DRAFT", "APPROVED", "PUBLISHED"])
def test_cancel_is_allowed_from_every_status_except_cancelled(make_alert, officer, start):
    alert = services.cancel_alert(make_alert(start), officer, "No longer needed")
    assert alert.status == "CANCELLED"


@pytest.mark.parametrize(
    "start, service",
    [
        ("DRAFT", services.publish_alert),  # cannot skip approval
        ("APPROVED", services.approve_alert),
        ("PUBLISHED", services.approve_alert),
        ("PUBLISHED", services.publish_alert),
        ("CANCELLED", services.approve_alert),
        ("CANCELLED", services.publish_alert),
    ],
)
def test_invalid_transitions_raise_a_clear_error(make_alert, officer, start, service):
    alert = make_alert(start)
    with pytest.raises(services.AlertError, match=f"cannot go from {start}"):
        service(alert, officer)
    alert.refresh_from_db()
    assert alert.status == start


def test_cancelling_twice_is_refused(make_alert, officer):
    with pytest.raises(services.AlertError, match="cannot go from CANCELLED to CANCELLED"):
        services.cancel_alert(make_alert("CANCELLED"), officer, "Again")


@pytest.mark.parametrize("reason", ["", "   ", None])
def test_cancel_needs_a_reason(make_alert, officer, reason):
    alert = make_alert("PUBLISHED")
    with pytest.raises(services.AlertError, match="reason is required"):
        services.cancel_alert(alert, officer, reason)
    alert.refresh_from_db()
    assert alert.status == "PUBLISHED"


def test_only_drafts_can_be_edited(make_alert, officer):
    alert = services.update_draft(make_alert(), officer, {"title_en": "Changed"})
    assert alert.title_en == "Changed"
    with pytest.raises(services.AlertError, match="Only DRAFT"):
        services.update_draft(make_alert("APPROVED"), officer, {"title_en": "Too late"})


def test_an_expired_alert_cannot_be_published(make_alert, officer):
    alert = make_alert("APPROVED")
    Alert.objects.filter(pk=alert.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    with pytest.raises(services.AlertError, match="expired"):
        services.publish_alert(alert, officer)


@pytest.mark.parametrize("missing", ["source_name", "source_url"])
def test_official_alert_without_a_source_is_rejected(officer, ward_a, missing):
    data = alert_data(ward_a, source_type="OFFICIAL", source_name="DHM", source_url="https://www.dhm.gov.np/")
    data[missing] = ""
    with pytest.raises(ValidationError, match="OFFICIAL alert needs a source"):
        services.create_alert(officer, data)
    assert not Alert.objects.exists()


def test_official_alert_with_a_source_is_accepted(officer, ward_a):
    data = alert_data(ward_a, source_type="OFFICIAL", source_name="DHM", source_url="https://www.dhm.gov.np/")
    assert services.create_alert(officer, data).source_type == "OFFICIAL"


def test_database_also_blocks_official_alert_without_source(make_alert):
    """Even code that skips the service cannot save it."""
    alert = make_alert()
    with pytest.raises(IntegrityError), transaction.atomic():
        Alert.objects.filter(pk=alert.pk).update(source_type="OFFICIAL")


# --- Second approver setting ---

def test_creator_may_approve_own_alert_by_default(make_alert, officer, settings):
    settings.ALERT_REQUIRE_SECOND_APPROVER = False
    assert services.approve_alert(make_alert(), officer).status == "APPROVED"


def test_second_approver_setting_blocks_the_creator(make_alert, officer, second_officer, settings):
    settings.ALERT_REQUIRE_SECOND_APPROVER = True
    alert = make_alert()
    with pytest.raises(services.AlertError, match="second person"):
        services.approve_alert(alert, officer)
    assert services.approve_alert(alert, second_officer).approved_by == second_officer


# --- Audit log ---

def test_every_action_is_audit_logged(make_alert, officer):
    alert = make_alert("PUBLISHED")
    services.cancel_alert(alert, officer, "Test reason")

    entries = AuditLog.objects.filter(target_type="alerts.Alert", target_id=str(alert.pk)).order_by("id")
    assert [entry.action for entry in entries] == [
        "alert.create", "alert.approve", "alert.publish", "alert.cancel"
    ]
    assert all(entry.actor == officer for entry in entries)
    assert entries.last().details == {"from": "PUBLISHED", "to": "CANCELLED", "reason": "Test reason"}


def test_refused_action_writes_no_audit_entry(make_alert, officer):
    alert = make_alert()
    before = AuditLog.objects.count()
    with pytest.raises(services.AlertError):
        services.publish_alert(alert, officer)
    assert AuditLog.objects.count() == before
