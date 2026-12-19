"""The dashboard's alert list: the "open" and "history" views, and the test-run flag.

All alerts here are SIMULATED test data."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.alerts import services
from apps.alerts.models import Alert
from apps.alerts.tests.conftest import alert_data

pytestmark = pytest.mark.django_db


def ids(response):
    assert response.status_code == 200, response.content
    return {alert["id"] for alert in response.json()}


@pytest.fixture
def alerts(make_alert):
    """One alert of each kind; the expired ones are moved into the past after they were made."""
    made = {
        "draft": make_alert(),
        "approved": make_alert("APPROVED"),
        "published": make_alert("PUBLISHED"),
        "cancelled": make_alert("CANCELLED"),
        "expired_draft": make_alert(),
        "expired_published": make_alert("PUBLISHED"),
    }
    past = timezone.now() - timedelta(hours=1)
    Alert.objects.filter(pk__in=[made["expired_draft"].pk, made["expired_published"].pk]).update(expires_at=past)
    return {name: alert.pk for name, alert in made.items()}


def test_open_view_has_drafts_approved_and_active_alerts(api, login_as, alerts):
    login_as("AUTHORITY")
    assert ids(api.get("/api/alerts/?view=open")) == {alerts["draft"], alerts["approved"], alerts["published"]}


def test_history_view_has_cancelled_and_expired_alerts(api, login_as, alerts):
    login_as("AUTHORITY")
    expected = {alerts["cancelled"], alerts["expired_draft"], alerts["expired_published"]}
    assert ids(api.get("/api/alerts/?view=history")) == expected


def test_every_alert_is_in_exactly_one_view_and_none_is_deleted(api, login_as, alerts):
    login_as("COORDINATOR")  # read-only staff see both views too
    open_ids, history_ids = ids(api.get("/api/alerts/?view=open")), ids(api.get("/api/alerts/?view=history"))
    assert open_ids.isdisjoint(history_ids)
    assert open_ids | history_ids == set(alerts.values()) == ids(api.get("/api/alerts/"))


def test_views_combine_with_the_other_filters(api, login_as, alerts):
    login_as("AUTHORITY")
    assert ids(api.get("/api/alerts/?view=history&status=PUBLISHED")) == {alerts["expired_published"]}


def test_an_unknown_view_is_refused(api, login_as, alerts):
    login_as("AUTHORITY")
    response = api.get("/api/alerts/?view=everything")
    assert response.status_code == 400
    assert "view" in response.json()


def test_alerts_by_a_test_account_are_marked_as_test_runs(api, login_as, make_alert, ward_a):
    login_as("AUTHORITY")
    real = make_alert()  # made by a normal officer
    tester = User.objects.create_user(
        "9800000077", "Test-pass-4821", full_name="Test robot", role="AUTHORITY", is_test_account=True
    )
    test_run = services.create_alert(tester, alert_data(ward_a))
    engine = make_alert()
    Alert.objects.filter(pk=engine.pk).update(created_by=None)  # like a risk-engine draft

    flags = {alert["id"]: alert["is_test_run"] for alert in api.get("/api/alerts/").json()}
    assert flags == {real.pk: False, test_run.pk: True, engine.pk: False}
    assert api.get(f"/api/alerts/{test_run.pk}/review/").json()["alert"]["is_test_run"] is True
