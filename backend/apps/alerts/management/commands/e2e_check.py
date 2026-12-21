"""End-to-end check of the RUNNING system, done as the dedicated test staff account.

    docker compose exec backend python manage.py e2e_check
    docker compose exec backend python manage.py e2e_check --with-risk
    docker compose exec backend python manage.py e2e_check --with-reports
    docker compose exec backend python manage.py e2e_check --with-risk --keep   (no clean-up)

pytest uses an empty test database and a fake Firebase. This command instead talks to the
real server over HTTP and uses the real database, Celery worker and Firebase, so it shows
whether the whole chain works right now:

  log in -> create SIMULATED alert -> approve -> publish -> listed in /api/alerts/active/
  -> push delivery recorded -> SMS deliveries recorded (TEST recipients only) -> cancel
  -> no longer listed

SMS: a SIMULATED alert may go only to SMS recipients marked TEST. The check fails if any SMS
row points to a non-test recipient. With the console provider (the default) nothing is really
sent: rows are SENT with provider_ref "console:...". Add the two TEST recipients with
"python manage.py seed_sms_recipients"; without them the SMS step is skipped.

--with-risk also checks the automatic path:
  simulate_rain -> risk engine -> automatic SIMULATED DRAFT -> approve -> publish
  -> listed -> push and SMS deliveries recorded -> (clean-up) cancelled -> no longer listed

--with-reports checks citizen hazard reports:
  test citizen logs in -> submits a SIMULATED report with a generated photo that carries GPS
  EXIF -> sees it in /api/reports/mine/ -> downloads the stored photo: no EXIF left
  -> staff: detail -> start review -> verify -> listed (without private data) in the public
  /api/reports/verified/ -> create draft alert: DRAFT, SIMULATED, Demo Ward A
  -> (clean-up) draft cancelled, report and photo deleted -> gone from /api/reports/verified/
The test citizen ("E2E Test Citizen (SIMULATED)", 9800000098) gets a new random password each
run, which is never stored. Rate limit: a citizen may send 5 reports per hour.

Everything it creates is SIMULATED. Afterwards, even if a step failed, its alerts are
cancelled, its reports deleted and the simulated rain of Demo Ward A is deleted, unless
--keep is given.
Phones subscribed to Demo Ward A WILL get the test pushes; their titles say TEST/SIMULATED.
Demo Ward A is a TEST ward, hidden from the public: the public endpoints are called with
?include_test=true, and the check also confirms the test alert is NOT in the plain public list.

The staff account comes from E2E_STAFF_PHONE and E2E_STAFF_PASSWORD (.env). It is created
if missing (role AUTHORITY). The command refuses to run as any other account.
"""
import http.cookiejar
import io
import json
import secrets
import time
import uuid
import urllib.error
import urllib.request
from collections import Counter
from datetime import timedelta
from io import StringIO

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q
from django.utils import timezone

from apps.accounts.management.commands.e2e_citizen import DEFAULT_PHONE as CITIZEN_PHONE
from apps.accounts.management.commands.e2e_citizen import ensure_citizen_account
from apps.accounts.models import User
from apps.alerts import services
from apps.alerts.models import Alert
from apps.geo.models import Ward
from apps.notifications.models import AlertDelivery, Device, SmsRecipient
from apps.reports.demo import demo_photo, has_gps
from apps.reports.models import HazardReport, delete_reports
from apps.risk import engine

WARD_NAME = "Demo Ward A"
STAFF_NAME = "E2E Test Staff (SIMULATED)"
OPEN = [Alert.Status.DRAFT, Alert.Status.APPROVED, Alert.Status.PUBLISHED]
CLEANUP_REASON = "e2e_check finished: automatic clean-up of SIMULATED test data."

TEST_ALERT = {
    "title_en": "[TEST - SIMULATED] e2e_check alert for Demo Ward A",
    "title_ne": "[परीक्षण - SIMULATED] डेमो वडा A का लागि e2e_check चेतावनी",
    "message_en": "Automatic system test. This is NOT a real warning and there is no flood risk "
    "behind it. It will be cancelled in a moment.",
    "message_ne": "स्वचालित प्रणाली परीक्षण। यो वास्तविक चेतावनी होइन र यसको पछाडि बाढीको कुनै जोखिम छैन। "
    "यो केही बेरमै रद्द गरिनेछ।",
    "instructions_en": "No action is needed.",
    "instructions_ne": "केही गर्नु पर्दैन।",
    "hazard": "FLOOD",
    "severity": "LOW",
    "source_type": "SIMULATED",
    "source_name": "CB-DEWS e2e_check (simulated test)",
}


def multipart(fields, files):
    """Encode form fields and files as multipart/form-data (what a phone sends with photos)."""
    boundary = uuid.uuid4().hex
    out = io.BytesIO()
    for name, value in fields.items():
        out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    for name, filename, content_type, content in files:
        out.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                  f"Content-Type: {content_type}\r\n\r\n".encode())
        out.write(content + b"\r\n")
    out.write(f"--{boundary}--\r\n".encode())
    return out.getvalue(), f"multipart/form-data; boundary={boundary}"


# The ONLY fields the public may see of a verified report (no reporter, description or photos).
PUBLIC_REPORT_FIELDS = {"hazard_type", "observed_at", "verified_at", "ward", "is_simulated"}


class StepFailed(Exception):
    """A step failed (already recorded). The steps after it cannot run."""


def ensure_staff_account(phone, password):
    """Return (user, created) for the test staff account. Creates it if missing.

    Refuses any existing account that is not this test account (wrong role or name, or a
    superuser), so the check can never run as someone's personal or admin account.
    """
    if not phone or not password:
        raise CommandError(
            "E2E_STAFF_PHONE and E2E_STAFF_PASSWORD are not set. Add them to .env "
            "(see .env.example), then run: docker compose up -d"
        )
    user = User.objects.filter(phone=phone).first()
    if user is None:
        try:
            validate_password(password, User(phone=phone, full_name=STAFF_NAME))
            user = User.objects.create_user(
                phone, password, full_name=STAFF_NAME, role=User.Role.AUTHORITY, is_test_account=True
            )
        except ValidationError as error:
            raise CommandError("Cannot create the test staff account: " + " ".join(error.messages))
        return user, True
    if user.role != User.Role.AUTHORITY or user.is_superuser or user.full_name != STAFF_NAME:
        raise CommandError(
            f"The account with phone {user.phone} is not the e2e test account (role {user.role}, "
            f'name "{user.full_name}"). Choose another E2E_STAFF_PHONE: e2e_check only runs as '
            f'an AUTHORITY account named "{STAFF_NAME}".'
        )
    if not user.is_active:
        raise CommandError(f"The test staff account {user.phone} is switched off (is_active=False).")
    if not user.is_test_account:  # accounts made before the flag existed
        user.is_test_account = True
        user.save(update_fields=["is_test_account"])
    return user, False


class Command(BaseCommand):
    help = "Run the alert chain (and with --with-risk the risk chain) against the live system."

    def add_arguments(self, parser):
        parser.add_argument("--with-risk", action="store_true", help="Also test simulate_rain -> risk engine -> draft.")
        parser.add_argument("--with-reports", action="store_true",
                            help="Also test citizen report -> photo cleaned -> verify -> public map -> draft alert.")
        parser.add_argument("--rain-mm", type=float, default=80,
                            help="SIMULATED rain for the last hour (default 80: CRITICAL from 75 mm/h).")
        parser.add_argument("--wait", type=int, default=60, help="Seconds to wait for each push delivery.")
        parser.add_argument("--base-url", default="http://localhost:8000", help="Where the API runs.")
        parser.add_argument("--keep", action="store_true", help="Do not clean up (leave the test data for a demo).")

    def handle(self, *args, **options):
        self.base_url = options["base_url"].rstrip("/")
        self.wait = options["wait"]
        self.results = []  # (status, step, detail)
        self.started = timezone.now()
        self.alert_ids = []  # alerts this run published or found, to check and clean up
        self.report_ids = []  # reports this run submitted, deleted at clean-up
        self.rain_added = False
        self.pushes_sent = 0
        self.sms_sent = 0
        self.push_recipients = f"phones subscribed to {WARD_NAME}"
        self.staff = None
        self.token = None
        self.ward = None

        try:
            self.prepare()
            self.alert_chain()
            if options["with_risk"]:
                self.risk_chain(options["rain_mm"])
            if options["with_reports"]:
                self.report_chain()
        except StepFailed:
            pass  # already recorded; the clean-up below still runs
        finally:
            if options["keep"]:
                self.record("SKIP", "Clean-up", "--keep given: test alerts, reports and SIMULATED rain left in place")
            elif self.ward is not None:
                self.cleanup()
        self.summary()

    # --- The chains ---

    def prepare(self):
        self.ward = Ward.objects.filter(name_en=WARD_NAME).first()
        self.expect(self.ward is not None, "Find Demo Ward A", f'ward "{WARD_NAME}" not found; run load_wards')
        self.staff, created = ensure_staff_account(settings.E2E_STAFF_PHONE, settings.E2E_STAFF_PASSWORD)
        self.record("PASS", "Test staff account", f"{self.staff.phone} (AUTHORITY), {'created now' if created else 'exists'}")

        status, body = self.staff_web_login()
        ok = status == 200 and "access" in body
        self.expect(ok, "Log in (POST /api/auth/web/login/, like the dashboard)",
                    f"HTTP {status}: {body}. If 401, the password in .env does not match the account.")
        self.token = body["access"]

    def alert_chain(self):
        expires = (timezone.now() + timedelta(hours=1)).isoformat()
        status, body = self.api("POST", "/api/alerts/", {**TEST_ALERT, "wards": [self.ward.pk], "expires_at": expires})
        ok = status == 201 and body.get("status") == "DRAFT" and body.get("source_type") == "SIMULATED"
        self.expect(ok, "Create SIMULATED alert", f"HTTP {status}: {body}")
        alert_id = body["id"]
        self.alert_ids.append(alert_id)
        self.record("PASS", "Create SIMULATED alert", f"alert #{alert_id} is DRAFT")

        self.change_status(alert_id, "approve", "APPROVED")
        self.change_status(alert_id, "publish", "PUBLISHED")
        self.check_listed(alert_id, True)
        self.check_push(alert_id)
        self.check_sms(alert_id)
        status, body = self.api("POST", f"/api/alerts/{alert_id}/cancel/", {"reason": CLEANUP_REASON})
        self.expect(status == 200 and body.get("status") == "CANCELLED", f"Cancel alert #{alert_id}", f"HTTP {status}: {body}")
        self.record("PASS", f"Cancel alert #{alert_id}", "CANCELLED")
        self.check_listed(alert_id, False)

    def risk_chain(self, mm):
        call_command("simulate_rain", ward=self.ward.pk, mm_per_hour=mm, hours=1, stdout=StringIO())
        self.rain_added = True
        self.record("PASS", "simulate_rain", f"{mm} mm in the last hour in {WARD_NAME} (SIMULATED)")

        mine = [a for a in engine.run() if a.ward_id == self.ward.pk]
        levels = ", ".join(f"{a.hazard} {a.level} ({a.data_source})" for a in mine)
        raised = [a for a in mine if a.level in ("HIGH", "CRITICAL") and a.data_source == "SIMULATED"]
        self.expect(bool(raised), "Risk engine", f"{WARD_NAME}: {levels or 'no assessment'}; expected HIGH or CRITICAL")
        self.record("PASS", "Risk engine", f"{WARD_NAME}: {levels}")

        # The draft may come from this run of the engine or from the one simulate_rain
        # queued on the worker; both are the same automatic path.
        drafts = list(
            Alert.objects.filter(
                wards=self.ward, source_type=Alert.SourceType.SIMULATED, created_by=None,
                risk_assessments__isnull=False, created_at__gte=self.started,
            ).distinct().order_by("hazard")  # FLOOD before LANDSLIDE
        )
        self.alert_ids += [a.pk for a in drafts]
        if not drafts:
            blocking = Alert.objects.filter(wards=self.ward, status__in=OPEN, expires_at__gt=timezone.now(),
                                            severity__in=["HIGH", "CRITICAL"]).values_list("pk", "severity")
            self.expect(False, "Automatic SIMULATED draft",
                        f"none created. Open HIGH/CRITICAL alerts that may block it (same or higher "
                        f"level): {list(blocking)}. Try a higher --rain-mm.")
        draft = drafts[0]
        self.expect(draft.status == Alert.Status.DRAFT, "Automatic SIMULATED draft", f"#{draft.pk} is {draft.status}")
        self.record("PASS", "Automatic SIMULATED draft",
                    f"#{draft.pk} {draft.severity} {draft.hazard} DRAFT"
                    + (f" (+{len(drafts) - 1} more, cancelled at clean-up)" if len(drafts) > 1 else ""))

        self.change_status(draft.pk, "approve", "APPROVED")
        self.change_status(draft.pk, "publish", "PUBLISHED")
        self.check_listed(draft.pk, True)
        self.check_push(draft.pk)
        self.check_sms(draft.pk)

    def report_chain(self):
        password = f"Sim-{secrets.token_urlsafe(18)}"  # new every run, never stored
        citizen, _created = ensure_citizen_account(CITIZEN_PHONE, password)
        status, body = self.api("POST", "/api/auth/login/", {"phone": CITIZEN_PHONE, "password": password}, auth=False)
        self.expect(status == 200 and "access" in body, "Test citizen logs in", f"HTTP {status}: {body}")
        citizen_token = body["access"]
        self.record("PASS", "Test citizen logs in", f"{citizen.phone} (CITIZEN, SIMULATED test account)")

        # Submit: a point inside Demo Ward A, with a generated photo that carries GPS EXIF.
        photo = demo_photo()
        inside = self.ward.boundary.point_on_surface
        fields = {
            "hazard_type": "FLOOD", "latitude": inside.y, "longitude": inside.x, "location_accuracy_m": 15,
            "description": "[TEST - SIMULATED] e2e_check report. Not real.", "is_simulated": "true",
        }
        status, body = self.api("POST", "/api/reports/", fields, token=citizen_token,
                                files=[("photos", "e2e-photo.jpg", "image/jpeg", photo)])
        if status == 429:
            self.expect(False, "Submit SIMULATED report", f"rate limit (5 reports per hour per citizen): {body}")
        ok = (status == 201 and body.get("status") == "SUBMITTED" and body.get("is_simulated") is True
              and body.get("ward") == self.ward.pk and len(body.get("photos", [])) == 1)
        self.expect(ok, "Submit SIMULATED report", f"HTTP {status}: {body}")
        report_id = body["id"]
        self.report_ids.append(report_id)
        self.record("PASS", "Submit SIMULATED report",
                    f"report #{report_id} SUBMITTED in {WARD_NAME} with 1 photo (sent with GPS EXIF: {has_gps(photo)})")

        status, body = self.api("GET", "/api/reports/mine/", token=citizen_token)
        self.expect(status == 200 and report_id in [r["id"] for r in body], "Report in /api/reports/mine/", f"HTTP {status}")
        self.record("PASS", "Report in /api/reports/mine/", f"{len(body)} report(s) by the test citizen")

        photo_url = self.photo_url(report_id, citizen_token)
        status, stored = self.api("GET", photo_url, token=citizen_token, raw=True)
        clean = status == 200 and stored[:2] == b"\xff\xd8" and not has_gps(stored) and b"Exif" not in stored
        self.expect(clean, "Stored photo has no EXIF/GPS", f"HTTP {status}, {len(stored)} bytes, GPS: {status == 200 and has_gps(stored)}")
        self.record("PASS", "Stored photo has no EXIF/GPS", f"JPEG, {len(stored)} bytes, no EXIF block")

        status, body = self.api("GET", f"/api/reports/{report_id}/")
        ok = status == 200 and body["reporter"]["phone"] == CITIZEN_PHONE and len(body["photos"]) == 1
        self.expect(ok, "Staff: report detail", f"HTTP {status}: {str(body)[:300]}")
        self.record("PASS", "Staff: report detail",
                    f"reporter and photo shown; {len(body['duplicate_hints'])} duplicate hint(s); "
                    f"allowed {body['allowed_actions']}")

        self.report_action(report_id, "start-review", None, "UNDER_REVIEW")
        self.report_action(report_id, "verify", {"note": "e2e_check: SIMULATED, verified by the test account."}, "VERIFIED")

        status, body = self.api("GET", "/api/reports/verified/?include_test=true", auth=False)
        feature = next((f for f in body.get("features", []) if f["id"] == report_id), None) if status == 200 else None
        keys = set(feature["properties"]) if feature else set()
        ok = feature is not None and feature["properties"]["is_simulated"] is True and keys == PUBLIC_REPORT_FIELDS
        self.expect(ok, "Public /api/reports/verified/", f"HTTP {status}, found={feature is not None}, fields={sorted(keys)}")
        self.record("PASS", "Public /api/reports/verified/", "listed as SIMULATED; no reporter, description or photos")

        status, body = self.api("POST", f"/api/reports/{report_id}/create-alert/")
        ok = (status == 201 and body.get("status") == "DRAFT" and body.get("source_type") == "SIMULATED"
              and body.get("wards") == [self.ward.pk])
        self.expect(ok, "Create draft alert from report", f"HTTP {status}: {body}")
        self.alert_ids.append(body["id"])
        self.record("PASS", "Create draft alert from report",
                    f"alert #{body['id']} DRAFT, SIMULATED (from a SIMULATED report), not published")

    def photo_url(self, report_id, token):
        status, body = self.api("GET", "/api/reports/mine/", token=token)
        report = next(r for r in body if r["id"] == report_id)
        return report["photos"][0]["url"]

    def report_action(self, report_id, action, body, expected):
        status, answer = self.api("POST", f"/api/reports/{report_id}/{action}/", body)
        step = f"Staff: {action} report #{report_id}"
        self.expect(status == 200 and answer["report"]["status"] == expected, step, f"HTTP {status}: {answer}")
        self.record("PASS", step, expected)

    def cleanup_reports(self):
        reports = HazardReport.objects.filter(pk__in=self.report_ids, is_simulated=True, reporter__is_test_account=True)
        count = reports.count()
        delete_reports(reports)
        self.record("PASS", "Clean-up: delete test reports", f"deleted {count} SIMULATED report(s) and photo(s)")
        status, body = self.api("GET", "/api/reports/verified/?include_test=true", auth=False)
        listed = [f["id"] for f in body.get("features", [])] if status == 200 else []
        gone = status == 200 and not set(self.report_ids) & set(listed)
        self.record("PASS" if gone else "FAIL", "Reports gone from /api/reports/verified/", f"HTTP {status}")

    def cleanup(self):
        # The SIMULATED rain goes first. Otherwise the scheduled risk-engine run (every 15 min)
        # can see the rain just after a draft was cancelled and make a new draft from it.
        if self.rain_added:
            out = StringIO()
            call_command("simulate_rain", clear=True, ward=self.ward.pk, stdout=out)
            levels = ", ".join(f"{a.hazard} {a.level}" for a in engine.run() if a.ward_id == self.ward.pk)
            self.record("PASS", "Clean-up: SIMULATED rain", f"{out.getvalue().strip()} Risk now: {levels}")

        actor = self.staff  # None if the account could not be set up: then the system cancels
        # This run's alerts, plus any automatic SIMULATED draft the engine made in this ward while
        # the run's rain was in place (also one made by a scheduled engine run).
        mine = Q(pk__in=self.alert_ids)
        engine_drafts = Q(created_by=None, created_at__gte=self.started, wards=self.ward) if self.rain_added else Q(pk__in=[])
        leftover = Alert.objects.filter(
            mine | engine_drafts, status__in=OPEN, source_type=Alert.SourceType.SIMULATED
        ).distinct()
        cancelled = [services.cancel_alert(alert, actor, CLEANUP_REASON).pk for alert in leftover]
        self.record("PASS", "Clean-up: cancel test alerts", f"cancelled {cancelled}" if cancelled else "nothing left open")
        for alert_id in cancelled:
            self.check_listed(alert_id, False, raise_on_fail=False)
        if self.report_ids:
            self.cleanup_reports()

    # --- Steps used by both chains ---

    def change_status(self, alert_id, action, expected):
        status, body = self.api("POST", f"/api/alerts/{alert_id}/{action}/")
        step = f"{action.capitalize()} alert #{alert_id}"
        self.expect(status == 200 and body.get("status") == expected, step, f"HTTP {status}: {body}")
        self.record("PASS", step, expected)

    def check_listed(self, alert_id, should_be, raise_on_fail=True):
        """Is the alert in the PUBLIC active list? (no login, like the app and website)"""
        status, body = self.api("GET", f"/api/alerts/active/?ward={self.ward.pk}&include_test=true", auth=False)
        listed = status == 200 and alert_id in [a["id"] for a in body]
        step = f"#{alert_id} {'in' if should_be else 'gone from'} GET /api/alerts/active/"
        ok = status == 200 and listed == should_be
        if ok:
            self.record("PASS", step, f"{len(body)} active alert(s) in {WARD_NAME} (asked with ?include_test=true)")
            if should_be:
                # Demo Ward A is a TEST ward: the public list without include_test must not show it.
                status, body = self.api("GET", "/api/alerts/active/", auth=False)
                hidden = status == 200 and alert_id not in [a["id"] for a in body]
                step = f"#{alert_id} hidden from the plain public list (test ward)"
                self.expect(hidden or not raise_on_fail, step, f"HTTP {status}, listed={not hidden}")
                self.record("PASS" if hidden else "FAIL", step, "not in GET /api/alerts/active/" if hidden else "LISTED")
        elif raise_on_fail:
            self.expect(False, step, f"HTTP {status}, listed={listed}")
        else:
            self.record("FAIL", step, f"HTTP {status}, listed={listed}")

    def check_push(self, alert_id):
        """Wait for the worker to record the push deliveries, then report them. A failed push
        is recorded but does not stop the chain, so the alert is still cancelled."""
        step = f"Push delivery for #{alert_id}"
        devices = Device.objects.filter(is_active=True, wards=self.ward).distinct().count()
        if devices == 0:
            self.record("SKIP", step, f"no active phone is subscribed to {WARD_NAME}, so no push was due")
            return
        self.stdout.write(f"  ... waiting up to {self.wait} s for the worker to send the push")
        deadline = time.monotonic() + self.wait
        while True:
            rows = list(AlertDelivery.objects.filter(alert_id=alert_id, channel=AlertDelivery.Channel.PUSH))
            done = rows and all(r.status != AlertDelivery.Status.QUEUED for r in rows)
            if done or time.monotonic() > deadline:
                break
            time.sleep(1)

        counts = Counter(r.status for r in rows)
        detail = ", ".join(f"{s} {n}" for s, n in sorted(counts.items())) or "no AlertDelivery record"
        errors = sorted({r.error for r in rows if r.error})
        if errors:
            detail += " | " + " | ".join(errors)[:300]
        if not rows:
            self.record("FAIL", step, f"no AlertDelivery after {self.wait} s. Is the worker running? (docker compose logs worker)")
        elif counts[AlertDelivery.Status.QUEUED] or counts[AlertDelivery.Status.FAILED]:
            self.record("FAIL", step, detail)
        else:
            self.pushes_sent += counts[AlertDelivery.Status.SENT]
            refs = ", ".join(r.provider_ref.rsplit("/", 1)[-1] for r in rows)
            self.record("PASS", step, f"{detail} to {devices} subscribed phone(s); FCM id {refs}")

    def check_sms(self, alert_id):
        """Wait for the worker to record the SMS deliveries. Checks the safety rule too: this
        SIMULATED alert must have reached ONLY active TEST recipients in the ward, each once."""
        step = f"SMS deliveries for #{alert_id}"
        expected = set(
            SmsRecipient.objects.filter(is_active=True, is_test=True, wards=self.ward).values_list("pk", flat=True)
        )
        provider = (settings.SMS_PROVIDER or "console").lower()
        if not expected:
            self.record("SKIP", step, f"no active TEST SMS recipient in {WARD_NAME} (run seed_sms_recipients)")
            return
        deadline = time.monotonic() + self.wait
        while True:
            rows = list(AlertDelivery.objects.filter(alert_id=alert_id, channel=AlertDelivery.Channel.SMS)
                        .select_related("sms_recipient"))
            done = len(rows) >= len(expected) and all(r.status != AlertDelivery.Status.QUEUED for r in rows)
            if done or time.monotonic() > deadline:
                break
            time.sleep(1)

        not_test = [r.sms_recipient_id for r in rows if not r.sms_recipient.is_test]
        if not_test:
            self.record("FAIL", step, f"SAFETY RULE BROKEN: SIMULATED alert has SMS rows for non-test recipients {not_test}")
            return
        counts = Counter(r.status for r in rows)
        detail = ", ".join(f"{s} {n}" for s, n in sorted(counts.items())) or "no SMS AlertDelivery record"
        errors = sorted({r.error for r in rows if r.error})
        if errors:
            detail += " | " + " | ".join(errors)[:300]
        reached = {r.sms_recipient_id for r in rows}
        if reached != expected:
            self.record("FAIL", step, f"{detail}; expected TEST recipients {sorted(expected)}, got {sorted(reached)}. "
                                      "Is the worker running the new code? (docker compose restart worker)")
        elif counts[AlertDelivery.Status.QUEUED] or counts[AlertDelivery.Status.FAILED]:
            self.record("FAIL", step, f"{detail} (provider {provider})")
        elif not all(r.message.startswith(("DEMO, NOT REAL:", "DEMO:")) for r in rows):
            self.record("FAIL", step, "an SMS for a SIMULATED alert does not start with DEMO")
        else:
            self.sms_sent += len(rows)
            parts = sum(r.sms_parts or 0 for r in rows)
            refs = ", ".join(r.provider_ref for r in rows)
            self.record("PASS", step, f"{detail} to {len(rows)} TEST recipient(s), {parts} SMS part(s), "
                                      f"provider {provider}, DEMO prefix present; {refs}")

    # --- Helpers ---

    def api(self, method, path, body=None, auth=True, token=None, files=None, raw=False):
        """Call the live API. Returns (HTTP status, JSON body), or the raw bytes if raw=True.

        token: log in as someone else for this call (e.g. the test citizen); default the staff.
        files: [(field, file name, content type, bytes)] -> sent as multipart/form-data with body.
        """
        headers = {"Accept": "*/*" if raw else "application/json"}
        data = None
        if files is not None:
            data, headers["Content-Type"] = multipart(body or {}, files)
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        token = token or (self.token if auth else None)
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                content = response.read()
                return response.status, content if raw else json.loads(content or b"null")
        except urllib.error.HTTPError as error:
            raw = error.read()
            try:
                return error.code, json.loads(raw)
            except ValueError:
                return error.code, raw.decode(errors="replace")[:300]
        except urllib.error.URLError as error:
            self.expect(False, "Reach the API", f"{self.base_url}: {error.reason}. Is the backend container running?")

    def staff_web_login(self):
        """Log the staff test account in the way the dashboard does (the app login refuses
        staff accounts): GET /api/auth/web/csrf/, then POST /api/auth/web/login/ with that CSRF
        token, keeping the cookies. Returns (HTTP status, JSON body); the body has "access"."""
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        credentials = {"phone": settings.E2E_STAFF_PHONE, "password": settings.E2E_STAFF_PASSWORD}
        try:
            with opener.open(self.base_url + "/api/auth/web/csrf/", timeout=20) as response:
                csrf = json.loads(response.read())["csrf_token"]
            request = urllib.request.Request(
                self.base_url + "/api/auth/web/login/", data=json.dumps(credentials).encode(), method="POST",
                headers={"Content-Type": "application/json", "Accept": "application/json", "X-CSRFToken": csrf},
            )
            with opener.open(request, timeout=20) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            raw = error.read()
            try:
                return error.code, json.loads(raw)
            except ValueError:
                return error.code, raw.decode(errors="replace")[:300]
        except urllib.error.URLError as error:
            self.expect(False, "Reach the API", f"{self.base_url}: {error.reason}. Is the backend container running?")

    def expect(self, condition, step, detail):
        """Record a FAIL and stop the chain if condition is false."""
        if not condition:
            self.record("FAIL", step, detail)
            raise StepFailed(step)

    def record(self, status, step, detail=""):
        self.results.append((status, step, detail))
        style = {"PASS": self.style.SUCCESS, "FAIL": self.style.ERROR, "SKIP": self.style.WARNING}[status]
        self.stdout.write(f"{style(status)}  {step}: {detail}")

    def summary(self):
        self.stdout.write("\n=== e2e_check summary ===")
        width = max(len(step) for _s, step, _d in self.results)
        for status, step, detail in self.results:
            style = {"PASS": self.style.SUCCESS, "FAIL": self.style.ERROR, "SKIP": self.style.WARNING}[status]
            self.stdout.write(f"{style(status)}  {step:<{width}}  {detail}")
        counts = Counter(s for s, _step, _d in self.results)
        totals = f"{counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped"
        if self.pushes_sent:
            self.stdout.write(f"\n{self.pushes_sent} push notification(s) were SENT to {self.push_recipients}.")
        if self.sms_sent:
            provider = (settings.SMS_PROVIDER or "console").lower()
            how = "logged only, NOT really sent (console provider)" if provider == "console" else f"sent via {provider}"
            self.stdout.write(f"{self.sms_sent} SMS to TEST recipients: {how}.")
        if counts["FAIL"]:
            raise CommandError(f"RESULT: FAIL ({totals})")
        self.stdout.write(self.style.SUCCESS(f"RESULT: PASS ({totals})"))
