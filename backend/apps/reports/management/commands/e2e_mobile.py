"""The server side of the mobile app's on-phone integration test (mobile/integration_test/).

The phone test registers a citizen in the app ("E2E Mobile Citizen (SIMULATED)", with a test
phone number given to both sides), sends a SIMULATED report with a generated photo, then waits
for its status to change in "My reports". Meanwhile this command, run on the computer:

    docker compose exec backend python manage.py e2e_mobile verify --phone 9800000096
      waits for that report, checks what arrived (SIMULATED, ward, photo shrunk on the phone and
      without EXIF, client_ref), then, as the E2E staff account over HTTP like e2e_check:
      start review -> verify with a message to the reporter -> waits for the reporter push record.

    docker compose exec backend python manage.py e2e_mobile cleanup --phone 9800000096
      deletes that test citizen with their reports, photos, push records and audit entries.

It only ever touches an account named exactly "E2E Mobile Citizen (SIMULATED)".
"""
import io
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from PIL import Image

from apps.accounts.models import User
from apps.alerts.management.commands.e2e_check import Command as E2ECheck
from apps.alerts.management.commands.e2e_check import StepFailed, ensure_staff_account
from apps.audit.models import AuditLog, log_action
from apps.geo.models import Ward
from apps.notifications.models import Device, ReportNotification
from apps.reports.models import HazardReport, delete_reports

MOBILE_NAME = "E2E Mobile Citizen (SIMULATED)"
DEFAULT_PHONE = "9800000096"  # made-up test number, next to e2e_citizen (98) and e2e staff (99)
PHONE_MAX_SIDE = 1600  # what the app shrinks photos to (photo_processor.dart)
REPORTER_MESSAGE = "[TEST - SIMULATED] Verified by e2e_mobile. Not real."


def mobile_citizen(phone):
    """The app-registered test citizen, or None. Refuses any other account with that number."""
    user = User.objects.filter(phone=phone).first()
    if user is not None and (user.full_name != MOBILE_NAME or user.role != User.Role.CITIZEN or user.is_staff):
        raise CommandError(
            f'The account with phone {phone} is not the mobile test account (name "{user.full_name}", '
            f"role {user.role}). Choose another --phone."
        )
    return user


class Command(E2ECheck):
    help = "Server side of the mobile on-phone test: verify the phone's report as e2e staff, or clean up."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["verify", "cleanup"])
        parser.add_argument("--phone", default=DEFAULT_PHONE, help=f"The test citizen's number (default {DEFAULT_PHONE}).")
        parser.add_argument("--wait", type=int, default=600, help="Seconds to wait for the phone's report.")
        parser.add_argument("--base-url", default="http://localhost:8000", help="Where the API runs.")

    def handle(self, *args, **options):
        if options["action"] == "cleanup":
            return self.cleanup_citizen(options["phone"])
        self.base_url = options["base_url"].rstrip("/")
        self.results = []
        self.pushes_sent = 0
        self.push_recipients = "the test citizen's phone (report update)"
        try:
            self.verify(options["phone"], options["wait"])
        except StepFailed:
            pass
        self.summary()

    def verify(self, phone, wait):
        staff, _ = ensure_staff_account(settings.E2E_STAFF_PHONE, settings.E2E_STAFF_PASSWORD)
        status, body = self.api("POST", "/api/auth/login/",
                                {"phone": settings.E2E_STAFF_PHONE, "password": settings.E2E_STAFF_PASSWORD}, auth=False)
        self.expect(status == 200, "Staff logs in", f"HTTP {status}: {body}")
        self.token = body["access"]
        self.record("PASS", "Staff logs in", f"{staff.phone} (AUTHORITY, test account)")

        self.stdout.write(f"  ... waiting up to {wait} s for the phone to register {phone} and send a report")
        deadline = time.monotonic() + wait
        report = None
        while time.monotonic() < deadline:
            citizen = mobile_citizen(phone)
            if citizen is not None:
                report = HazardReport.objects.filter(reporter=citizen).order_by("-id").first()
                if report is not None:
                    break
            time.sleep(2)
        self.expect(report is not None, "Phone registered and sent a report", f"nothing from {phone} after {wait} s")
        if not citizen.is_test_account:  # registered through the normal app screen: mark it as test data
            citizen.is_test_account = True
            citizen.save(update_fields=["is_test_account"])
        self.record("PASS", "Citizen registered in the app", f"{citizen.full_name} {citizen.phone} (CITIZEN), marked as test account")

        ward = Ward.objects.filter(name_en="Demo Ward A").first()
        ok = (report.status == "SUBMITTED" and report.is_simulated and report.ward_id == getattr(ward, "pk", None)
              and report.client_ref is not None and not report.location_adjusted and report.location_accuracy_m)
        self.expect(ok, "Report arrived as sent", (
            f"#{report.pk} status {report.status}, simulated {report.is_simulated}, ward {report.ward_id}, "
            f"client_ref {report.client_ref}, adjusted {report.location_adjusted}, accuracy {report.location_accuracy_m}"))
        self.record("PASS", "Report arrived as sent", (
            f"#{report.pk} {report.hazard_type} SUBMITTED, SIMULATED, Demo Ward A, ±{report.location_accuracy_m:.0f} m, "
            f"client_ref {str(report.client_ref)[:8]}…"))

        photos = list(report.photos.all())
        self.expect(len(photos) == 1, "One photo stored", f"{len(photos)} photos")
        data = photos[0].image.open("rb").read()
        with Image.open(io.BytesIO(data)) as image:
            size, exif = image.size, image.getexif()
        ok = max(size) <= PHONE_MAX_SIDE and not exif and b"Exif" not in data
        self.expect(ok, "Photo shrunk on the phone, no EXIF", f"{size[0]}x{size[1]} px, EXIF tags {len(exif)}")
        self.record("PASS", "Photo shrunk on the phone, no EXIF", f"{size[0]}x{size[1]} px (sent 3000x2000), {len(data) // 1024} KB")

        devices = Device.objects.filter(user=citizen, is_active=True).count()
        self.record("PASS" if devices else "SKIP", "Phone linked to the account",
                    f"{devices} device(s)" if devices else "no device linked (push not available in this run)")

        self.report_action(report.pk, "start-review", None, "UNDER_REVIEW")
        self.report_action(report.pk, "verify", {"note": "e2e_mobile: SIMULATED test.", "reporter_message": REPORTER_MESSAGE}, "VERIFIED")

        if devices:
            self.stdout.write("  ... waiting up to 60 s for the reporter push")
            push_deadline = time.monotonic() + 60
            rows = []
            while time.monotonic() < push_deadline:
                rows = list(ReportNotification.objects.filter(report=report, report_status="VERIFIED"))
                if rows and all(r.status != "QUEUED" for r in rows):
                    break
                time.sleep(1)
            sent = [r for r in rows if r.status == "SENT"]
            detail = ", ".join(f"{r.status} {r.error[:80]}".strip() for r in rows) or "no ReportNotification record"
            self.record("PASS" if sent and len(sent) == len(rows) else "FAIL", "Reporter push recorded", detail)
            self.pushes_sent = len(sent)

    def cleanup_citizen(self, phone):
        citizen = mobile_citizen(phone)
        if citizen is None:
            self.stdout.write(f"No mobile test account with phone {phone}: nothing to clean up.")
            return
        with transaction.atomic():
            reports = HazardReport.objects.filter(reporter=citizen)
            report_ids = [str(pk) for pk in reports.values_list("pk", flat=True)]
            counts = {
                "reports": len(report_ids),
                "push records": ReportNotification.objects.filter(report__in=reports).count(),
                "audit entries": AuditLog.objects.filter(
                    Q(actor=citizen) | Q(target_type=HazardReport._meta.label, target_id__in=report_ids)
                ).delete()[0],
                "devices unlinked": Device.objects.filter(user=citizen).update(user=None),
            }
            delete_reports(reports)  # also the photo files and (cascade) the push records
            citizen.delete()
            log_action(None, "e2e.mobile_cleanup", details={"phone": phone, **counts})
        self.stdout.write(self.style.SUCCESS(
            f"Deleted {MOBILE_NAME} ({phone}): " + ", ".join(f"{n} {k}" for k, n in counts.items())
        ))
