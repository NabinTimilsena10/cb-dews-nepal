"""Tests for the read-only audit log API (/api/audit/)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog, log_action

pytestmark = pytest.mark.django_db


@pytest.fixture
def entries(login_as):
    officer = login_as("AUTHORITY")
    old = log_action(officer, "alert.create", None, {"n": 1})
    AuditLog.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=3))
    approve = log_action(officer, "alert.approve", None, {"n": 2})
    engine = log_action(None, "risk.engine_run", None, {"n": 3})
    return officer, old, approve, engine


def ids(response):
    assert response.status_code == 200, response.content
    return [e["id"] for e in response.json()["results"]]


def test_newest_first_with_actor_name_and_role_but_no_phone(api, entries):
    officer, old, approve, engine = entries
    response = api.get("/api/audit/")

    assert ids(response) == [engine.pk, approve.pk, old.pk]
    first_by_person = response.json()["results"][1]
    assert (first_by_person["actor_name"], first_by_person["actor_role"]) == ("AUTHORITY", "AUTHORITY")
    assert "phone" not in str(response.json())
    assert response.json()["results"][0]["actor"] is None  # done by the system


def test_filters(api, entries):
    officer, old, approve, engine = entries
    since = (timezone.now() - timedelta(days=1)).isoformat()

    assert ids(api.get("/api/audit/", {"action": "alert.approve"})) == [approve.pk]
    assert ids(api.get("/api/audit/", {"action": "alert."})) == [approve.pk, old.pk]  # prefix
    assert ids(api.get("/api/audit/", {"system": "true"})) == [engine.pk]
    assert ids(api.get("/api/audit/", {"actor": officer.pk})) == [approve.pk, old.pk]
    assert ids(api.get("/api/audit/", {"since": since})) == [engine.pk, approve.pk]


def test_paginated(api, entries):
    response = api.get("/api/audit/", {"limit": 2})

    assert response.json()["count"] == 3
    assert len(response.json()["results"]) == 2
    assert response.json()["next"]


def test_bad_filter_gives_400(api, entries):
    assert api.get("/api/audit/", {"since": "yesterday"}).status_code == 400


def test_action_names_for_the_filter_list(api, entries):
    assert api.get("/api/audit/actions/").json() == ["alert.approve", "alert.create", "risk.engine_run"]


def test_read_only(api, entries):
    assert api.post("/api/audit/", {"action": "x"}, format="json").status_code == 405
    assert api.delete("/api/audit/").status_code == 405


@pytest.mark.parametrize("role, code", [("CITIZEN", 403), (None, 401)])
def test_citizens_and_visitors_are_refused(api, login_as, role, code):
    if role:
        login_as(role)
    assert api.get("/api/audit/").status_code == code
