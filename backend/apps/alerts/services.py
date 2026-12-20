"""The rules for an alert's life. Views, the admin and commands call these functions;
none of them change an alert's status any other way.

    DRAFT ──approve──> APPROVED ──publish──> PUBLISHED
      └─────────────────┴──────────cancel──────┴──> CANCELLED (a reason is required)

Every action is written to the audit log. Publishing also queues the push notifications and SMS.
"""
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import log_action
from apps.notifications.tasks import send_alert_push, send_alert_sms

from .models import Alert

Status = Alert.Status

# For each status, the statuses it may change to.
ALLOWED = {
    Status.DRAFT: {Status.APPROVED, Status.CANCELLED},
    Status.APPROVED: {Status.PUBLISHED, Status.CANCELLED},
    Status.PUBLISHED: {Status.CANCELLED},
    Status.CANCELLED: set(),
}


# Who may create and change alerts.
STAFF_ROLES = [User.Role.AUTHORITY, User.Role.ADMIN]


class AlertError(Exception):
    """An action that breaks the alert rules. The message says why, in plain words."""


@transaction.atomic
def create_alert(user, data):
    """Create a new alert. It always starts as DRAFT (decision D5): nothing goes out
    until someone approves and publishes it. user is None when the system creates it."""
    data = dict(data)
    wards = data.pop("wards")
    alert = Alert(**data, status=Status.DRAFT, created_by=user)
    alert.full_clean(exclude=["wards"])  # includes the OFFICIAL-needs-a-source rule
    alert.save()
    alert.wards.set(wards)
    log_action(user, "alert.create", alert, {"source_type": alert.source_type, "severity": alert.severity})
    return alert


@transaction.atomic
def update_draft(alert, user, data):
    """Change an alert's content. Only drafts can be edited; once approved, the text is final."""
    alert = _lock(alert)
    if alert.status != Status.DRAFT:
        raise AlertError(f"Only DRAFT alerts can be edited. This alert is {alert.status}.")
    data = dict(data)
    wards = data.pop("wards", None)
    for field, value in data.items():
        setattr(alert, field, value)
    alert.full_clean(exclude=["wards"])
    alert.save()
    if wards is not None:
        alert.wards.set(wards)
    log_action(user, "alert.update", alert, {"fields": sorted(data) + (["wards"] if wards is not None else [])})
    return alert


@transaction.atomic
def approve_alert(alert, user):
    alert = _lock(alert)
    _check_transition(alert, Status.APPROVED)
    if (
        settings.ALERT_REQUIRE_SECOND_APPROVER
        and alert.created_by_id is not None
        and user is not None
        and alert.created_by_id == user.pk
    ):
        raise AlertError("A second person must approve this alert: you cannot approve your own alert.")
    alert.status = Status.APPROVED
    alert.approved_by = user
    alert.approved_at = timezone.now()
    alert.save()
    log_action(user, "alert.approve", alert, {"from": Status.DRAFT, "to": Status.APPROVED})
    return alert


@transaction.atomic
def publish_alert(alert, user):
    alert = _lock(alert)
    _check_transition(alert, Status.PUBLISHED)
    if alert.expires_at <= timezone.now():
        raise AlertError("This alert has already expired. Change expires_at in a new alert instead.")
    alert.status = Status.PUBLISHED
    alert.published_at = timezone.now()
    alert.save()
    log_action(user, "alert.publish", alert, {"from": Status.APPROVED, "to": Status.PUBLISHED})
    # Queue the push and the SMS only after the transaction is saved, so the worker never sees
    # an unpublished alert. robust=True: if Redis is down, the error is logged and the
    # publish still succeeds (the alert is already visible in the app and on the web).
    # Two separate tasks, so a problem in one channel never holds up the other.
    alert_id = alert.pk
    transaction.on_commit(lambda: send_alert_push.delay(alert_id), robust=True)
    transaction.on_commit(lambda: send_alert_sms.delay(alert_id), robust=True)
    return alert


@transaction.atomic
def cancel_alert(alert, user, reason):
    alert = _lock(alert)
    _check_transition(alert, Status.CANCELLED)
    reason = (reason or "").strip()
    if not reason:
        raise AlertError("A reason is required to cancel an alert.")
    previous = alert.status
    alert.status = Status.CANCELLED
    alert.cancelled_reason = reason
    alert.save()
    log_action(user, "alert.cancel", alert, {"from": previous, "to": Status.CANCELLED, "reason": reason})
    return alert


def allowed_actions(alert, user):
    """What this user may do with the alert right now: a list from "edit", "approve",
    "publish" and "cancel". The dashboard shows only these buttons. The functions above
    still check every rule again when the action is actually done."""
    if user is None or not user.is_authenticated or user.role not in STAFF_ROLES:
        return []  # citizens and ward coordinators (read-only)
    actions = []
    if alert.status == Status.DRAFT:
        actions.append("edit")
        own = alert.created_by_id is not None and alert.created_by_id == user.pk
        if not (settings.ALERT_REQUIRE_SECOND_APPROVER and own):
            actions.append("approve")
    if Status.PUBLISHED in ALLOWED[alert.status] and alert.expires_at > timezone.now():
        actions.append("publish")
    if Status.CANCELLED in ALLOWED[alert.status]:
        actions.append("cancel")
    return actions


def _lock(alert):
    """Re-read the alert and lock its row until the transaction ends, so two people
    clicking at the same moment cannot, for example, both publish it."""
    return Alert.objects.select_for_update().get(pk=alert.pk)


def _check_transition(alert, new_status):
    if new_status not in ALLOWED[alert.status]:
        raise AlertError(f"An alert cannot go from {alert.status} to {new_status}.")
