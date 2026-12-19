"""simulate_report: SIMULATED demo reports for the dashboard, and --clear. All data is made up."""
import pytest
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.models import User
from apps.geo.models import DataSource, Ward
from apps.reports.models import HazardReport

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo_ward(db):
    box = Polygon.from_bbox((83.970, 28.200, 83.980, 28.210))
    return Ward.objects.create(name_en="Demo Ward A", name_ne="डेमो वडा A", ward_number=1, municipality="Demo",
                               boundary=MultiPolygon(box, srid=4326), is_pilot=True, data_source=DataSource.SIMULATED)


def run(*args):
    from io import StringIO
    out = StringIO()
    call_command("simulate_report", *args, stdout=out)
    return out.getvalue().strip().splitlines()


def test_creates_a_simulated_report_by_the_test_citizen(settings, demo_ward):
    settings.DEBUG = True
    report_id = int(run("--photos", "2", "--hazard", "LANDSLIDE")[-1])
    report = HazardReport.objects.get(pk=report_id)
    assert report.is_simulated and report.status == "SUBMITTED"
    assert report.ward == demo_ward and report.hazard_type == "LANDSLIDE"
    assert report.photos.count() == 2
    assert report.reporter.is_test_account and not report.reporter.has_usable_password()
    assert report.description.startswith("[SIMULATED]")


def test_outside_and_clear(settings, demo_ward):
    settings.DEBUG = True
    outside = HazardReport.objects.get(pk=int(run("--outside")[-1]))
    assert outside.ward is None
    real = HazardReport.objects.create(reporter=User.objects.create_user("9833333333", None, full_name="Real"),
                                       hazard_type="FLOOD", location=outside.location, observed_at=outside.observed_at)
    run("--clear")
    assert list(HazardReport.objects.all()) == [real]  # only SIMULATED test reports are deleted


def test_refuses_without_debug_and_refuses_a_real_account(settings, demo_ward):
    settings.DEBUG = False
    with pytest.raises(CommandError, match="DEBUG"):
        run()
    settings.DEBUG = True
    User.objects.create_user("9800000098", None, full_name="Someone Real")
    with pytest.raises(CommandError, match="not the e2e test citizen"):
        run()
    assert not HazardReport.objects.exists()
