"""Tests for: python manage.py seed_demo_alerts"""
import pytest
from django.core.management import CommandError, call_command

from apps.alerts.models import Alert
from apps.audit.models import AuditLog

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo_ward_a(ward_a):
    ward_a.name_en = "Demo Ward A"
    ward_a.save()
    return ward_a


def test_seed_creates_one_active_simulated_alert(demo_ward_a):
    call_command("seed_demo_alerts")
    alert = Alert.objects.active().get()
    assert alert.source_type == "SIMULATED"
    assert alert.hazard == "FLOOD"
    assert "DEMO" in alert.title_en and "डेमो" in alert.title_ne
    assert list(alert.wards.all()) == [demo_ward_a]
    # Done by the system: logged with no actor.
    assert list(AuditLog.objects.filter(actor=None).values_list("action", flat=True).order_by("id")) == [
        "alert.create", "alert.approve", "alert.publish"
    ]


def test_seed_twice_does_not_duplicate(demo_ward_a):
    call_command("seed_demo_alerts")
    call_command("seed_demo_alerts")
    assert Alert.objects.count() == 1


def test_seed_without_wards_explains_what_to_do(db):
    with pytest.raises(CommandError, match="load_wards"):
        call_command("seed_demo_alerts")
