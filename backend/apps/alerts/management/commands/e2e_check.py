"""End-to-end check of the RUNNING system, done as the dedicated test staff account.

    docker compose exec backend python manage.py e2e_check
    docker compose exec backend python manage.py e2e_check --with-risk
    docker compose exec backend python manage.py e2e_check --with-risk --keep   (no clean-up)

pytest uses an empty test database and a fake Firebase. This command instead talks to the
real server over HTTP and uses the real database, Celery worker and Firebase, so it shows
whether the whole chain works right now:

  log in -> create SIMULATED alert -> approve -> publish -> listed in /api/alerts/active/
  -> push delivery recorded -> cancel -> no longer listed

--with-risk also checks the automatic path:
  simulate_rain -> risk engine -> automatic SIMULATED DRAFT -> approve -> publish
  -> listed -> push delivery recorded -> (clean-up) cancelled -> no longer listed

Everything it creates is SIMULATED. Afterwards, even if a step failed, its alerts are
cancelled and the simulated rain of Demo Ward A is deleted, unless --keep is given.
Phones subscribed to Demo Ward A WILL get the test pushes; their titles say TEST/SIMULATED.

The staff account comes from E2E_STAFF_PHONE and E2E_STAFF_PASSWORD (.env). It is created
if missing (role AUTHORITY). The command refuses to run as any other account.
"""
import json
import time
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

from apps.accounts.models import User
from apps.alerts import services
from apps.alerts.models import Alert
from apps.geo.models import Ward
from apps.notifications.models import AlertDelivery, Device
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
        self.rain_added = False
        self.pushes_sent = 0
        self.staff = None
        self.token = None
        self.ward = None

        try:
            self.prepare()
            self.alert_chain()
            if options["with_risk"]:
                self.risk_chain(options["rain_mm"])
        except StepFailed:
            pass  # already recorded; the clean-up below still runs
        finally:
            if options["keep"]:
                self.record("SKIP", "Clean-up", "--keep given: test alerts and SIMULATED rain left in place")
            elif self.ward is not None:
                self.cleanup()
        self.summary()

    # --- The chains ---

    def prepare(self):
        self.ward = Ward.objects.filter(name_en=WARD_NAME).first()
        self.expect(self.ward is not None, "Find Demo Ward A", f'ward "{WARD_NAME}" not found; run load_wards')
        self.staff, created = ensure_staff_account(settings.E2E_STAFF_PHONE, settings.E2E_STAFF_PASSWORD)
        self.record("PASS", "Test staff account", f"{self.staff.phone} (AUTHORITY), {'created now' if created else 'exists'}")

        status, body = self.api("POST", "/api/auth/login/",
                                {"phone": settings.E2E_STAFF_PHONE, "password": settings.E2E_STAFF_PASSWORD})
        ok = status == 200 and "access" in body
        self.expect(ok, "Log in (POST /api/auth/login/)",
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

    # --- Steps used by both chains ---

    def change_status(self, alert_id, action, expected):
        status, body = self.api("POST", f"/api/alerts/{alert_id}/{action}/")
        step = f"{action.capitalize()} alert #{alert_id}"
        self.expect(status == 200 and body.get("status") == expected, step, f"HTTP {status}: {body}")
        self.record("PASS", step, expected)

    def check_listed(self, alert_id, should_be, raise_on_fail=True):
        """Is the alert in the PUBLIC active list? (no login, like the app and website)"""
        status, body = self.api("GET", f"/api/alerts/active/?ward={self.ward.pk}", auth=False)
        listed = status == 200 and alert_id in [a["id"] for a in body]
        step = f"#{alert_id} {'in' if should_be else 'gone from'} GET /api/alerts/active/"
        ok = status == 200 and listed == should_be
        if ok:
            self.record("PASS", step, f"{len(body)} active alert(s) in {WARD_NAME}")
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

    # --- Helpers ---

    def api(self, method, path, body=None, auth=True):
        """Call the live API. Returns (HTTP status, JSON body)."""
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if auth and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.status, json.loads(response.read() or b"null")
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
            self.stdout.write(f"\n{self.pushes_sent} push notification(s) were SENT to phones subscribed to {WARD_NAME}.")
        if counts["FAIL"]:
            raise CommandError(f"RESULT: FAIL ({totals})")
        self.stdout.write(self.style.SUCCESS(f"RESULT: PASS ({totals})"))
