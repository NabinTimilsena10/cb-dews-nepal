"""Create SIMULATED citizen hazard reports for demos and tests (development only).

    docker compose exec backend python manage.py simulate_report                 # 1 flood report in Demo Ward A
    docker compose exec backend python manage.py simulate_report --hazard LANDSLIDE --photos 2 --north-m 120
    docker compose exec backend python manage.py simulate_report --outside      # outside the pilot wards
    docker compose exec backend python manage.py simulate_report --clear        # delete all SIMULATED test reports

Every report is is_simulated=True, sent by the "E2E Test Citizen (SIMULATED)" test account
(created without a usable password if missing), and has generated photos that say SIMULATED.
They go through the normal services.submit_report (the photos are cleaned the same way) and
start as SUBMITTED, so staff can review them in the dashboard. The last line printed is the
new report's id (used by the Playwright tests).
"""
from datetime import timedelta

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.management.commands.e2e_citizen import CITIZEN_NAME, DEFAULT_PHONE
from apps.accounts.models import User
from apps.geo.models import Ward
from apps.reports import services
from apps.reports.demo import demo_photo
from apps.reports.models import HazardReport, delete_reports

WARD_NAME = "Demo Ward A"
METRES_PER_DEGREE_LAT = 111_195
DESCRIPTIONS = {
    "FLOOD": "[SIMULATED] Water is coming over the footpath near the river. Test report, not real.",
    "LANDSLIDE": "[SIMULATED] Mud and stones have come down the slope above the houses. Test report, not real.",
    "HEAVY_RAIN": "[SIMULATED] Very heavy rain for the last hour. Test report, not real.",
    "ROAD_BLOCKED": "[SIMULATED] The road is blocked by fallen rocks. Test report, not real.",
    "OTHER": "[SIMULATED] Something dangerous was seen here. Test report, not real.",
}


def test_citizen():
    """The SIMULATED test citizen. Refuses a real person's account with the same phone number."""
    user = User.objects.filter(phone=DEFAULT_PHONE).first()
    if user is None:
        user = User.objects.create_user(DEFAULT_PHONE, None, full_name=CITIZEN_NAME, role=User.Role.CITIZEN,
                                        is_test_account=True)  # None = no usable password
    if user.full_name != CITIZEN_NAME or user.role != User.Role.CITIZEN or not user.is_test_account:
        raise CommandError(f"The account {DEFAULT_PHONE} is not the e2e test citizen. Nothing was created.")
    return user


def simulated_reports():
    """Reports that --clear deletes: SIMULATED and sent by a test account. Never anything else."""
    return HazardReport.objects.filter(is_simulated=True, reporter__is_test_account=True)


class Command(BaseCommand):
    help = "Create a SIMULATED citizen hazard report (or --clear them). Development only."

    def add_arguments(self, parser):
        parser.add_argument("--hazard", default="FLOOD", choices=HazardReport.HazardType.values)
        parser.add_argument("--photos", type=int, default=1, help="Generated photos, 0-3 (default 1).")
        parser.add_argument("--north-m", type=float, default=0,
                            help="Metres north of the centre of Demo Ward A (to place reports near each other).")
        parser.add_argument("--outside", action="store_true", help="Place it outside every pilot ward.")
        parser.add_argument("--minutes-ago", type=int, default=10, help="When it was observed (default 10).")
        parser.add_argument("--clear", action="store_true", help="Delete all SIMULATED test reports and their photos.")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("simulate_report only runs when DEBUG is True (development).")
        if options["clear"]:
            reports = simulated_reports()
            count = reports.count()
            delete_reports(reports)
            self.stdout.write(f"Deleted {count} SIMULATED test report(s) and their photos.")
            return
        if not 0 <= options["photos"] <= 3:
            raise CommandError("--photos must be 0 to 3.")

        ward = Ward.objects.filter(name_en=WARD_NAME).first()
        if ward is None:
            raise CommandError(f'Ward "{WARD_NAME}" not found. Run: python manage.py load_wards')
        centre = ward.boundary.point_on_surface  # a point that is surely inside the ward
        lat, lng = centre.y + options["north_m"] / METRES_PER_DEGREE_LAT, centre.x
        if options["outside"]:
            lat, lng = lat + 0.5, lng + 0.5  # about 55 km away

        photos = [
            SimpleUploadedFile(f"simulated-{i}.jpg", demo_photo(), content_type="image/jpeg")
            for i in range(options["photos"])
        ]
        report = services.submit_report(test_citizen(), {
            "hazard_type": options["hazard"],
            "description": DESCRIPTIONS[options["hazard"]],
            "latitude": lat,
            "longitude": lng,
            "location_accuracy_m": 15,
            "observed_at": timezone.now() - timedelta(minutes=options["minutes_ago"]),
            "is_simulated": True,
        }, photos)
        where = report.ward.name_en if report.ward else "outside the pilot wards"
        self.stdout.write(self.style.SUCCESS(
            f"Created SIMULATED {report.hazard_type} report in {where} with {len(photos)} photo(s). id:"
        ))
        self.stdout.write(str(report.pk))
