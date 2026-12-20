"""User acceptance testing (UAT): the demo scenario for a test session, and removing it afterwards.

    docker compose exec backend python manage.py uat_setup               # before EVERY session
    docker compose exec backend python manage.py uat_reset               # only shows what it would delete
    docker compose exec backend python manage.py uat_reset --confirm     # after the last session

The scenario, all in the pilot ward Pokhara-9 and all SIMULATED (decision D4):
  1. "Prepared" alert: a SIMULATED HIGH flood alert, already APPROVED, which the facilitator
     publishes during a citizen session so the test phone gets a push.
  2. Automatic draft: SIMULATED rain for the last hour, then the real risk engine, which makes
     its own SIMULATED DRAFT (decision D5) for an officer to review and publish. The open flood
     alert of step 1 stops a second flood draft, so the engine's draft is the LANDSLIDE one.
  3. One SIMULATED citizen report (SUBMITTED, with a generated photo) for an officer to verify.
  4. One SIMULATED evacuation centre whose name says DEMO.
Accounts (all is_test_account, made-up numbers): "UAT Officer (TEST)" for the dashboard,
"UAT Demo Reporter (TEST)" who sent the demo report (no password), and "UAT Participant P01
(TEST)" ... for the citizens, so each participant's practice report is kept apart. No real
person's phone number is ever stored. Their reports are SIMULATED because they are test accounts.

uat_setup can be run again before each session: it cancels what the previous session used
(published alerts, the officer's own drafts) and makes a fresh prepared alert, automatic draft
and demo report. It also refreshes the SIMULATED rain: the HIGH risk lasts only about 1-2 hours.

uat_reset deletes all of it: the accounts and everything they made, the SIMULATED automatic
drafts and SIMULATED risk assessments of the UAT ward since the officer account was created,
the SIMULATED rain of that ward, the demo centre, and their audit entries. Then it runs the
risk engine once, so the ward shows its real (modelled) risk again. Like purge_e2e_data, both
commands refuse to run when DEBUG is False.
"""
import secrets
from datetime import timedelta
from io import StringIO

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog, log_action
from apps.geo.models import DataSource, EvacuationCentre, Ward
from apps.monitoring.models import Reading, ReadingSource
from apps.notifications.models import AlertDelivery
from apps.reports import services as report_services
from apps.reports.demo import demo_photo
from apps.reports.models import HazardReport, delete_reports
from apps.risk import engine
from apps.risk.auto_alerts import INSTRUCTIONS
from apps.risk.models import Hazard, Metric, RiskAssessment, Threshold

from . import services
from .models import Alert

DEFAULT_WARD_NUMBER = 9
DEFAULT_PARTICIPANTS = 12
MAX_PARTICIPANTS = 30
PREPARED_HOURS = 8  # how long the prepared alert can be published / stays active

# Made-up numbers next to the e2e test accounts (9800000098, 9800000099).
OFFICER = ("9800000090", "UAT Officer (TEST)", User.Role.AUTHORITY)
REPORTER = ("9800000091", "UAT Demo Reporter (TEST)", User.Role.CITIZEN)


def participant(number):
    """P01 -> ("9800000101", "UAT Participant P01 (TEST)", CITIZEN)."""
    return (f"98000001{number:02d}", f"UAT Participant P{number:02d} (TEST)", User.Role.CITIZEN)


CENTRE_NAME_EN = "[DEMO] UAT practice shelter (not real)"
CENTRE_NAME_NE = "[डेमो] UAT अभ्यास आश्रयस्थल (वास्तविक होइन)"

REPORT_TEXT = (
    "[SIMULATED - UAT] Water is coming over the footpath near the river. "
    "Practice report for a user test, not real."
)


def prepared_alert_data(ward):
    instructions_en, instructions_ne = INSTRUCTIONS[("FLOOD", "HIGH")]
    return {
        "title_en": f"[UAT DEMO - NOT REAL] High flood risk: {ward.name_en}",
        "title_ne": f"[UAT डेमो - वास्तविक होइन] {ward.name_ne}: बाढीको उच्च जोखिम",
        "message_en": (
            f"PRACTICE ALERT for a user test. This is SIMULATED: there is no real flood risk in {ward.name_en}. "
            "A real alert would say here that heavy rain is expected and the river may rise in the next hours."
        ),
        "message_ne": (
            f"प्रयोगकर्ता परीक्षणका लागि अभ्यास चेतावनी। यो नक्कली (SIMULATED) हो: {ward.name_ne} मा बाढीको "
            "वास्तविक जोखिम छैन। वास्तविक चेतावनीमा यहाँ आगामी घण्टाहरूमा भारी वर्षा हुने र नदी बढ्न सक्ने कुरा लेखिन्थ्यो।"
        ),
        "instructions_en": instructions_en,
        "instructions_ne": instructions_ne,
        "hazard": Alert.Hazard.FLOOD,
        "severity": Alert.Severity.HIGH,
        "source_type": Alert.SourceType.SIMULATED,
        "source_name": "CB-DEWS user acceptance test (simulated)",
        "wards": [ward],
        "expires_at": timezone.now() + timedelta(hours=PREPARED_HOURS),
    }


# --- Helpers ---


def require_debug():
    if not settings.DEBUG:
        raise CommandError("The UAT commands only run when DEBUG is True (development). Nothing was changed.")


def uat_ward(ward_number):
    ward = Ward.objects.filter(is_pilot=True, ward_number=ward_number).first()
    if ward is None:
        raise CommandError(f"There is no pilot ward number {ward_number}. Run: python manage.py load_wards")
    return ward


def uat_accounts():
    """Every UAT account. Matched on all three marks, so a real person's account never is."""
    return User.objects.filter(
        is_test_account=True, is_superuser=False, full_name__startswith="UAT ", full_name__endswith="(TEST)",
        phone__startswith="9800000",
    )


def new_password():
    """Easy to read aloud and type on a phone, e.g. "k7mp-x2qa-9tnd" (no 0/o, 1/l/i)."""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3))


def ensure_account(spec, password=None):
    """Return (user, created). password=None: no usable password (nobody logs in as it).
    Refuses an existing account with that phone that is not this UAT account."""
    phone, name, role = spec
    user = User.objects.filter(phone=phone).first()
    if user is None:
        if password is not None:
            try:
                validate_password(password, User(phone=phone, full_name=name))
            except ValidationError as error:
                raise CommandError("Password rejected: " + " ".join(error.messages))
        user = User.objects.create_user(phone, password, full_name=name, role=role, is_test_account=True)
        return user, True
    if user.full_name != name or user.role != role or not user.is_test_account or user.is_superuser:
        raise CommandError(
            f'The account {phone} is not the UAT account "{name}" (it is "{user.full_name}", {user.role}). '
            "Nothing was created."
        )
    return user, False


def set_password(user, password):
    user.set_password(password)
    user.is_active = True
    user.save(update_fields=["password", "is_active"])


def uat_start():
    """When UAT began: the creation of the officer account (None if there is none)."""
    officer = User.objects.filter(phone=OFFICER[0], full_name=OFFICER[1], is_test_account=True).first()
    return officer.created_at if officer else None


def auto_drafts_q(ward, start):
    """The risk engine's SIMULATED alerts for the UAT ward since UAT began."""
    if start is None:
        return Q(pk__in=[])
    return Q(
        created_by__isnull=True, source_type=Alert.SourceType.SIMULATED,
        risk_assessments__ward=ward, risk_assessments__data_source=ReadingSource.SIMULATED,
        created_at__gte=start,
    )


def uat_alerts(ward):
    accounts = uat_accounts()
    ids = Alert.objects.filter(Q(created_by__in=accounts) | auto_drafts_q(ward, uat_start())).values("pk")
    return Alert.objects.filter(pk__in=ids)  # without the joins, so .delete() and .update() work


def rain_for_high(ward):
    """SIMULATED mm for the last hour that makes the LANDSLIDE RAIN_1H rule HIGH (halfway between
    HIGH and CRITICAL), read from the active thresholds: the ward's own, else the default."""
    rules = Threshold.objects.filter(hazard=Hazard.LANDSLIDE, metric=Metric.RAIN_1H, is_active=True)
    rule = rules.filter(ward=ward).first() or rules.filter(ward__isnull=True).first()
    if rule is None:
        raise CommandError("No active LANDSLIDE RAIN_1H threshold, so the risk engine cannot make a draft.")
    return round((rule.high_mm + rule.critical_mm) / 2, 1)


# --- uat_setup ---


def setup_scenario(ward_number=DEFAULT_WARD_NUMBER, participants=DEFAULT_PARTICIPANTS, new_passwords=False):
    """Make the scenario ready for one session. Returns what the command prints."""
    require_debug()
    if not 1 <= participants <= MAX_PARTICIPANTS:
        raise CommandError(f"--participants must be 1 to {MAX_PARTICIPANTS}.")
    ward = uat_ward(ward_number)
    result = {"ward": ward}

    with transaction.atomic():
        # Accounts. A password is made only when it is needed: a new account, or --new-passwords.
        officer, created = ensure_account(OFFICER)
        if created or new_passwords:
            result["officer_password"] = new_password()
            set_password(officer, result["officer_password"])
        reporter, _ = ensure_account(REPORTER)
        people = [ensure_account(participant(n)) for n in range(1, participants + 1)]
        if new_passwords or any(created for _, created in people):
            # One shared password for all participant accounts: the facilitator logs in for them.
            result["participant_password"] = new_password()
            for user, _ in people:
                set_password(user, result["participant_password"])
        result["officer"], result["participants"] = officer, [user for user, _ in people]

        # What the previous session used goes; the fresh items stay.
        fresh_prepared = Alert.objects.open().filter(
            created_by=officer, status=Alert.Status.APPROVED, title_en=prepared_alert_data(ward)["title_en"],
        ).first()
        fresh_auto = Alert.objects.open().filter(auto_drafts_q(ward, uat_start()), status=Alert.Status.DRAFT).first()
        keep = [a.pk for a in (fresh_prepared, fresh_auto) if a is not None]
        result["cancelled"] = []
        for alert in uat_alerts(ward).filter(pk__in=Alert.objects.open().values("pk")).exclude(pk__in=keep):
            services.cancel_alert(alert, None, "UAT: cleared before the next test session.")
            result["cancelled"].append(alert.pk)

        # 1. The prepared alert, approved and ready for the facilitator to publish.
        if fresh_prepared is None:
            fresh_prepared = services.create_alert(officer, prepared_alert_data(ward))
            fresh_prepared = services.approve_alert(fresh_prepared, None)  # None: works with the second-approver rule
        result["prepared"] = fresh_prepared

        # 3. The demo report to verify.
        report = HazardReport.objects.filter(reporter=reporter, status=HazardReport.Status.SUBMITTED).first()
        if report is None:
            photo = SimpleUploadedFile("uat-demo.jpg", demo_photo(), content_type="image/jpeg")
            report = report_services.submit_report(reporter, {
                "hazard_type": HazardReport.HazardType.FLOOD,
                "description": REPORT_TEXT,
                "latitude": ward.boundary.point_on_surface.y,
                "longitude": ward.boundary.point_on_surface.x,
                "location_accuracy_m": 15,
                "observed_at": timezone.now() - timedelta(minutes=20),
                "is_simulated": True,
            }, [photo])
        result["report"] = report

        # 4. The demo evacuation centre, a little north of a point inside the ward.
        centre = EvacuationCentre.objects.filter(name_en=CENTRE_NAME_EN, data_source=DataSource.SIMULATED).first()
        if centre is None:
            location = ward.boundary.point_on_surface
            centre = EvacuationCentre(
                name_en=CENTRE_NAME_EN, name_ne=CENTRE_NAME_NE, location=location, capacity=100,
                facilities="DEMO, not real: drinking water, toilets, first aid. / डेमो, वास्तविक होइन: खानेपानी, शौचालय, प्राथमिक उपचार।",
                data_source=DataSource.SIMULATED,
                source_name="CB-DEWS user acceptance test (SIMULATED, not a real centre)",
                verified_on=timezone.localdate(),
            )
            centre.full_clean()
            centre.save()
        elif not centre.is_active:
            centre.is_active = True
            centre.save(update_fields=["is_active", "updated_at"])
        result["centre"] = centre

        # 2. SIMULATED rain for the last hour (replaces earlier values, so the risk stays fresh).
        result["rain_mm"] = rain_for_high(ward)
        call_command("simulate_rain", ward=ward.pk, mm_per_hour=result["rain_mm"], hours=1, stdout=StringIO())
        # simulate_rain fills the hour ending on the last full hour; the engine ignores a source
        # whose latest reading is FRESH_HOURS old, so the SIMULATED HIGH risk ends then.
        last_hour = timezone.localtime().replace(minute=0, second=0, microsecond=0)
        result["risk_until"] = last_hour + timedelta(hours=engine.FRESH_HOURS)

    # The engine runs outside the transaction above, the same way the Celery task does.
    engine.run()
    auto = Alert.objects.open().filter(auto_drafts_q(ward, uat_start()), status=Alert.Status.DRAFT).first()
    if auto is None:
        raise CommandError(
            "The risk engine made no SIMULATED automatic draft. Check the thresholds and that "
            f"{ward.name_en} has an active monitoring point. The rest of the scenario was created."
        )
    result["auto"] = auto
    log_action(None, "uat.setup", ward, {
        "prepared_alert": fresh_prepared.pk, "auto_draft": auto.pk, "report": report.pk, "centre": centre.pk,
        "cancelled": result["cancelled"], "participants": participants, "rain_mm": result["rain_mm"],
    })
    return result


# --- uat_reset ---


def uat_data(ward):
    """The querysets uat_reset deletes."""
    accounts = uat_accounts()
    start = uat_start()
    alerts = uat_alerts(ward)
    reports = HazardReport.objects.filter(reporter__in=accounts)
    centres = EvacuationCentre.objects.filter(name_en=CENTRE_NAME_EN, data_source=DataSource.SIMULATED)
    assessments = RiskAssessment.objects.none()
    if start is not None:
        assessments = RiskAssessment.objects.filter(
            ward=ward, data_source=ReadingSource.SIMULATED, assessed_at__gte=start
        )

    def ids(queryset):
        return [str(pk) for pk in queryset.values_list("pk", flat=True)]

    return {
        "accounts": accounts,
        "alerts": alerts,
        "deliveries": AlertDelivery.objects.filter(alert__in=alerts),
        "reports": reports,
        "centres": centres,
        "assessments": assessments,
        "readings": Reading.objects.filter(source=ReadingSource.SIMULATED, point__ward=ward),
        "audit": AuditLog.objects.filter(
            Q(actor__in=accounts)
            | Q(action="uat.setup")
            | Q(target_type=Alert._meta.label, target_id__in=ids(alerts))
            | Q(target_type=HazardReport._meta.label, target_id__in=ids(reports))
            | Q(target_type=EvacuationCentre._meta.label, target_id__in=ids(centres))
            | Q(target_type=RiskAssessment._meta.label, target_id__in=ids(assessments))
        ),
    }


def blockers(data):
    """Real data that a UAT account acted on. Deleting the account would delete or break its
    history, so the reset stops and says what to look at."""
    problems = []
    for alert in Alert.objects.filter(approved_by__in=data["accounts"]).exclude(pk__in=data["alerts"]):
        problems.append(f"alert #{alert.pk} ({alert.title_en}) was approved by a UAT account")
    for report in HazardReport.objects.filter(reviewed_by__in=data["accounts"]).exclude(pk__in=data["reports"]):
        problems.append(f"report #{report.pk} (not a UAT report) was reviewed by a UAT account")
    return problems


def reset(ward_number=DEFAULT_WARD_NUMBER, keep_accounts=False):
    """Delete the UAT data. Returns how many rows of each kind were deleted."""
    require_debug()
    ward = uat_ward(ward_number)
    with transaction.atomic():
        data = uat_data(ward)
        problems = blockers(data)
        if problems:
            raise CommandError("Nothing was deleted, because: " + "; ".join(problems) + ".")
        names = list(data["accounts"].values_list("full_name", flat=True))
        counts = {
            # Audit first (matched by ids), deliveries before alerts (they PROTECT their alert),
            # reports before the accounts (they PROTECT their reporter and reviewer).
            "audit": data["audit"].delete()[0],
            "deliveries": data["deliveries"].delete()[0],
            "reports": data["reports"].count(),
            "alerts": data["alerts"].count(),
            "assessments": data["assessments"].count(),
            "centres": data["centres"].count(),
            "readings": data["readings"].count(),
        }
        delete_reports(data["reports"])  # also deletes the photo files
        data["alerts"].delete()
        data["assessments"].delete()
        data["centres"].delete()
        data["readings"].delete()
        counts["accounts"] = 0
        if not keep_accounts:
            counts["accounts"] = len(names)
            data["accounts"].delete()  # their phones' Device rows stay, with user set to empty
        log_action(None, "uat.reset", ward, {**counts, "accounts_deleted": [] if keep_accounts else names})
    engine.run()  # the ward's current risk is worked out again from real (modelled) data only
    return counts
