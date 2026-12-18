"""Tests for log_action() and the read-only admin."""
import pytest
from django.contrib.auth.models import AnonymousUser

from apps.accounts.models import User
from apps.audit.models import AuditLog, log_action

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user("9833333333", "Test-pass-4821", full_name="Audit Tester", role="ADMIN")


def test_log_action_records_who_what_and_target(user, ward_a):
    entry = log_action(user, "ward.check", ward_a, {"note": "test"})
    assert (entry.actor, entry.action) == (user, "ward.check")
    assert (entry.target_type, entry.target_id) == ("geo.Ward", str(ward_a.pk))
    assert entry.details == {"note": "test"} and entry.created_at is not None


@pytest.mark.parametrize("actor", [None, AnonymousUser()])
def test_system_and_anonymous_actions_have_no_actor(actor):
    entry = log_action(actor, "system.run")
    assert entry.actor is None and entry.target_type == "" and entry.details == {}


def test_admin_is_read_only(client, user):
    user.is_staff = user.is_superuser = True
    user.save()
    client.force_login(user)
    entry = log_action(user, "test.action")

    assert client.get("/admin/audit/auditlog/").status_code == 200
    assert client.get(f"/admin/audit/auditlog/{entry.pk}/change/").status_code == 200  # view only
    assert client.get("/admin/audit/auditlog/add/").status_code == 403
    assert client.post(f"/admin/audit/auditlog/{entry.pk}/delete/", {"post": "yes"}).status_code == 403
    assert AuditLog.objects.filter(pk=entry.pk).exists()
