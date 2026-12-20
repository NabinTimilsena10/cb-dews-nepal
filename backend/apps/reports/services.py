"""The rules for a hazard report's life. Views, commands and tests call these functions;
nothing else changes a report's status.

    SUBMITTED ──start review──> UNDER_REVIEW ──verify──────────> VERIFIED
                                     ├────────reject (note)────> REJECTED
                                     └──mark duplicate (note,──> DUPLICATE
                                          which report it repeats)

VERIFIED, REJECTED and DUPLICATE are final for the normal review. The one exception: staff
can WITHDRAW a verification that was a mistake (e.g. a developer's own test report):
VERIFIED ──withdraw (note)──> REJECTED, only while no open alert was made from it
(withdraw_verification). Every action is written to the audit log; earlier entries stay.
When a report reaches one of these final statuses, the reporter's phones get a push
(notifications/tasks.py), with the optional reporter_message: a short reply staff write for
the citizen. The review note itself stays staff-only.
From a VERIFIED report, staff can make a DRAFT alert (create_draft_alert); it is never
published automatically (decision D5).
"""
from datetime import timedelta

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.alerts import services as alert_services
from apps.alerts.models import Alert
from apps.audit.models import log_action
from apps.geo.models import Ward
from apps.notifications.tasks import send_report_status_push

from .models import HazardReport, ReportPhoto
from .photos import MAX_PHOTOS, PhotoError, clean_photo

Status = HazardReport.Status

# For each status, the statuses it may change to.
ALLOWED = {
    Status.SUBMITTED: {Status.UNDER_REVIEW},
    Status.UNDER_REVIEW: {Status.VERIFIED, Status.REJECTED, Status.DUPLICATE},
    Status.VERIFIED: set(),
    Status.REJECTED: set(),
    Status.DUPLICATE: set(),
}

# The one way back from a final status: withdraw_verification (staff mistakes only).
WITHDRAW = {Status.VERIFIED: {Status.REJECTED}}

# Who may review reports and make alerts from them (the same people who manage alerts).
STAFF_ROLES = [User.Role.AUTHORITY, User.Role.ADMIN]

# Duplicate hints: same hazard, this close, and observed this near in time.
DUPLICATE_RADIUS_M = 300
DUPLICATE_WINDOW = timedelta(hours=6)

# A draft alert made from a report lasts this long unless staff change it.
ALERT_HOURS = 6


class ReportError(Exception):
    """An action that breaks the report rules. The message says why, in plain words."""


def pilot_ward_at(point, simulated=False):
    """The pilot ward containing the point (PostGIS ST_Contains), or None if it is outside them all.
    A SIMULATED report may also be placed in a test ward; a real report never is."""
    wards = Ward.objects.assessed() if simulated else Ward.objects.filter(is_pilot=True)
    return wards.filter(boundary__contains=point).order_by("is_test", "id").first()


def already_submitted(user, client_ref):
    """The report this user already sent with this app reference, or None. The app sends a
    report again when it did not get the answer (weak network); this stops a second copy."""
    if not client_ref:
        return None
    return HazardReport.objects.filter(reporter=user, client_ref=client_ref).first()


def submit_report(user, data, photos=()):
    """Save a citizen's report. data has hazard_type, description, latitude, longitude and
    optionally location_accuracy_m, location_adjusted, observed_at, is_simulated and client_ref.
    photos are uploaded files.

    Every photo is checked and cleaned first, so a bad photo means nothing is saved at all.
    A report by an automated test account is always SIMULATED.
    """
    photos = list(photos)
    if len(photos) > MAX_PHOTOS:
        raise ReportError(f"At most {MAX_PHOTOS} photos per report.")
    try:
        cleaned = [clean_photo(photo) for photo in photos]
    except PhotoError as error:
        raise ReportError(str(error))

    point = Point(data["longitude"], data["latitude"], srid=4326)  # GeoJSON order: x = longitude
    is_simulated = bool(data.get("is_simulated")) or user.is_test_account
    with transaction.atomic():
        report = HazardReport.objects.create(
            reporter=user,
            hazard_type=data["hazard_type"],
            description=data.get("description", "").strip(),
            location=point,
            location_accuracy_m=data.get("location_accuracy_m"),
            location_adjusted=bool(data.get("location_adjusted")),
            client_ref=data.get("client_ref"),
            ward=pilot_ward_at(point, simulated=is_simulated),
            observed_at=data.get("observed_at") or timezone.now(),
            is_simulated=is_simulated,
        )
        for photo in cleaned:
            ReportPhoto.objects.create(
                report=report,
                image=ContentFile(photo.image, name="photo.jpg"),  # stored under a random name
                thumbnail=ContentFile(photo.thumbnail, name="thumb.jpg"),
                width=photo.width,
                height=photo.height,
            )
        log_action(user, "report.submit", report, {
            "hazard_type": report.hazard_type, "ward": report.ward_id, "photos": len(cleaned),
            "is_simulated": report.is_simulated, "location_adjusted": report.location_adjusted,
        })
    return report


@transaction.atomic
def start_review(report, user):
    report = _change(report, user, Status.UNDER_REVIEW, note="")
    log_action(user, "report.start_review", report, {"from": Status.SUBMITTED, "to": Status.UNDER_REVIEW})
    return report


@transaction.atomic
def verify_report(report, user, note="", reporter_message=""):
    report = _change(report, user, Status.VERIFIED, note, reporter_message)
    log_action(user, "report.verify", report, {
        "from": Status.UNDER_REVIEW, "to": Status.VERIFIED, "note": report.review_note,
        "reporter_message": report.reporter_message,
    })
    return report


@transaction.atomic
def reject_report(report, user, note, reporter_message=""):
    if not (note or "").strip():
        raise ReportError("A note is required to reject a report.")
    report = _change(report, user, Status.REJECTED, note, reporter_message)
    log_action(user, "report.reject", report, {
        "from": Status.UNDER_REVIEW, "to": Status.REJECTED, "note": report.review_note,
        "reporter_message": report.reporter_message,
    })
    return report


@transaction.atomic
def mark_duplicate(report, user, note, duplicate_of, reporter_message=""):
    if not (note or "").strip():
        raise ReportError("A note is required to mark a report as a duplicate.")
    if duplicate_of is None:
        raise ReportError("Choose the report that this one repeats.")
    if duplicate_of.pk == report.pk:
        raise ReportError("A report cannot be a duplicate of itself.")
    if duplicate_of.status == Status.DUPLICATE:
        raise ReportError(
            f"Report #{duplicate_of.pk} is itself a duplicate of #{duplicate_of.duplicate_of_id}. Choose that one instead."
        )
    report = _change(report, user, Status.DUPLICATE, note, reporter_message, duplicate_of=duplicate_of)
    log_action(user, "report.duplicate", report, {
        "from": Status.UNDER_REVIEW, "to": Status.DUPLICATE, "duplicate_of": duplicate_of.pk, "note": report.review_note,
        "reporter_message": report.reporter_message,
    })
    return report


@transaction.atomic
def withdraw_verification(report, user, note, reporter_message=""):
    """Take back a verification made by mistake: VERIFIED -> REJECTED. It disappears from the
    public map at once. A note (why) is required. Refused while an alert made from the report
    is not CANCELLED: cancel that alert first, so nothing public still rests on the report.
    The earlier verify entries stay in the audit log; this adds report.withdraw.
    The message written to the reporter when it was verified is replaced (or removed)."""
    if not (note or "").strip():
        raise ReportError("A note is required to withdraw a verification.")
    locked = _lock(report)
    if locked.alert_id is not None and locked.alert.status != Alert.Status.CANCELLED:
        raise ReportError(f"Alert #{locked.alert_id} was made from this report. Cancel that alert first.")
    report = _change(report, user, Status.REJECTED, note, reporter_message, rules=WITHDRAW, new_reporter_message=True)
    log_action(user, "report.withdraw", report, {
        "from": Status.VERIFIED, "to": Status.REJECTED, "note": report.review_note,
        "reporter_message": report.reporter_message,
    })
    return report


def duplicate_hints(report):
    """Other reports of the same hazard within 300 m, observed within 6 hours before or after
    this one, nearest first, each with .distance (metres). A hint for staff, never automatic.

    The time window is around the report's own time, so an older report still gets sensible hints.
    """
    return (
        HazardReport.objects.exclude(pk=report.pk)
        .filter(
            hazard_type=report.hazard_type,
            observed_at__gte=report.observed_at - DUPLICATE_WINDOW,
            observed_at__lte=report.observed_at + DUPLICATE_WINDOW,
            # PostGIS distance on the sphere, in metres (the coordinates are degrees).
            location__distance_lte=(report.location, D(m=DUPLICATE_RADIUS_M)),
        )
        .annotate(distance=Distance("location", report.location))
        .select_related("ward")
        .order_by("distance", "-observed_at")
    )


# Alert text made from a report. {ward} and {time} are filled in. Staff can edit the draft.
HAZARD_TO_ALERT = {
    HazardReport.HazardType.FLOOD: Alert.Hazard.FLOOD,
    HazardReport.HazardType.LANDSLIDE: Alert.Hazard.LANDSLIDE,
    HazardReport.HazardType.HEAVY_RAIN: Alert.Hazard.HEAVY_RAIN,
    HazardReport.HazardType.ROAD_BLOCKED: Alert.Hazard.OTHER,
    HazardReport.HazardType.OTHER: Alert.Hazard.OTHER,
}
HAZARD_WORDS = {
    # (English, Nepali)
    "FLOOD": ("Flooding", "बाढी"),
    "LANDSLIDE": ("A landslide", "पहिरो"),
    "HEAVY_RAIN": ("Heavy rain", "भारी वर्षा"),
    "ROAD_BLOCKED": ("A blocked road", "सडक अवरोध"),
    "OTHER": ("A hazard", "जोखिम"),
}
INSTRUCTIONS = {
    "FLOOD": ("Keep away from the river and low-lying areas. Do not walk or drive through flood water. "
              "Follow instructions from DHM and local authorities.",
              "खोला र होचो ठाउँबाट टाढा रहनुहोस्। बाढीको पानीमा नहिँड्नुहोस् र सवारी नचलाउनुहोस्। "
              "जल तथा मौसम विज्ञान विभाग र स्थानीय निकायको निर्देशन पालना गर्नुहोस्।"),
    "LANDSLIDE": ("Keep away from steep slopes and the landslide area. Move to a safe place if you live nearby. "
                  "Follow instructions from local authorities.",
                  "भिराला ठाउँ र पहिरो गएको क्षेत्रबाट टाढा रहनुहोस्। नजिकै बस्नुहुन्छ भने सुरक्षित ठाउँमा जानुहोस्। "
                  "स्थानीय निकायको निर्देशन पालना गर्नुहोस्।"),
}
DEFAULT_INSTRUCTIONS = (
    "Avoid the area if you can and take care. Follow instructions from local authorities.",
    "सम्भव भए उक्त क्षेत्रमा नजानुहोस् र सावधानी अपनाउनुहोस्। स्थानीय निकायको निर्देशन पालना गर्नुहोस्।",
)


def alert_draft_data(report):
    """The fields of the draft alert made from a VERIFIED report. The citizen's own words are
    NOT copied (they may name people); staff add details when they edit the draft."""
    ward = report.ward
    when = timezone.localtime(report.observed_at).strftime("%Y-%m-%d %H:%M")
    what_en, what_ne = HAZARD_WORDS[report.hazard_type]
    do_en, do_ne = INSTRUCTIONS.get(report.hazard_type, DEFAULT_INSTRUCTIONS)
    simulated = report.is_simulated
    prefix_en = "[SIMULATED] " if simulated else ""
    prefix_ne = "[SIMULATED - वास्तविक होइन] " if simulated else ""
    data = {
        "title_en": f"{prefix_en}{what_en} reported in {ward.name_en}",
        "title_ne": f"{prefix_ne}{ward.name_ne} मा {what_ne} भएको सूचना",
        "message_en": (
            f"{what_en} was reported by a member of the community in {ward.name_en} at {when} (Nepal time). "
            "The report has been checked and verified by the authority."
        ),
        "message_ne": (
            f"{ward.name_ne} मा {when} (नेपाल समय) मा समुदायका एक सदस्यले {what_ne} भएको सूचना दिनुभएको छ। "
            "उक्त सूचना अधिकारीले जाँच गरी पुष्टि गरेका छन्।"
        ),
        "instructions_en": do_en,
        "instructions_ne": do_ne,
        "hazard": HAZARD_TO_ALERT[report.hazard_type],
        "severity": Alert.Severity.MODERATE,  # a starting point: staff choose the right level
        # Decision D4: the label must be true. A demo report can only make a SIMULATED alert.
        "source_type": Alert.SourceType.SIMULATED if simulated else Alert.SourceType.COMMUNITY,
        "source_name": f"Verified community report #{report.pk}" + (" (simulated)" if simulated else ""),
        "wards": [ward],
        "expires_at": timezone.now() + timedelta(hours=ALERT_HOURS),
    }
    return data


@transaction.atomic
def create_draft_alert(report, user):
    """Make a DRAFT alert from a VERIFIED report and link the two. Never approved or published here."""
    report = _lock(report)
    if report.status != Status.VERIFIED:
        raise ReportError(f"Only VERIFIED reports can become an alert. This report is {report.status}.")
    if report.ward_id is None:
        raise ReportError("This report is outside the pilot wards, so there is no ward to alert.")
    if report.alert_id is not None and report.alert.status != Alert.Status.CANCELLED:
        raise ReportError(f"Alert #{report.alert_id} was already made from this report.")
    alert = alert_services.create_alert(user, alert_draft_data(report))  # always DRAFT; logs alert.create
    report.alert = alert
    report.save(update_fields=["alert", "updated_at"])
    log_action(user, "report.create_alert", report, {"alert": alert.pk, "source_type": alert.source_type})
    return alert


def allowed_actions(report, user):
    """What this user may do with the report now: from "start_review", "verify", "reject",
    "duplicate", "create_alert" and "withdraw". The dashboard shows only these buttons; the
    functions above check every rule again when the action is done."""
    if user is None or not user.is_authenticated or user.role not in STAFF_ROLES:
        return []
    if report.status == Status.SUBMITTED:
        return ["start_review"]
    if report.status == Status.UNDER_REVIEW:
        return ["verify", "reject", "duplicate"]
    if report.status == Status.VERIFIED:
        if report.alert_id is not None and report.alert.status != Alert.Status.CANCELLED:
            return []  # an open alert rests on it: no second alert, and no withdrawing
        return (["create_alert"] if report.ward_id is not None else []) + ["withdraw"]
    return []


def _lock(report):
    """Re-read the report and lock its row until the transaction ends, so two staff members
    clicking at the same moment cannot both decide it."""
    # of=("self",): lock only the report's row. PostgreSQL cannot lock the empty side of the
    # LEFT JOIN that select_related("alert") makes when the report has no alert yet.
    return HazardReport.objects.select_for_update(of=("self",)).select_related("alert").get(pk=report.pk)


# The statuses the reporter is told about by push. UNDER_REVIEW is not: it is only a step.
NOTIFY_REPORTER = {Status.VERIFIED, Status.REJECTED, Status.DUPLICATE}


def _change(report, user, new_status, note, reporter_message="", duplicate_of=None, rules=ALLOWED,
            new_reporter_message=False):
    """new_reporter_message: replace the message to the reporter even with an empty one (used by
    withdraw, whose old message was written for the verification)."""
    report = _lock(report)
    if new_status not in rules.get(report.status, set()):
        raise ReportError(f"A report cannot go from {report.status} to {new_status}.")
    report.status = new_status
    report.reviewed_by = user
    report.reviewed_at = timezone.now()
    if note:
        report.review_note = note.strip()
    if new_reporter_message or (reporter_message and reporter_message.strip()):
        report.reporter_message = (reporter_message or "").strip()
    if duplicate_of is not None:
        report.duplicate_of = duplicate_of
    report.save()
    if new_status in NOTIFY_REPORTER:
        # Queued only once the decision is saved; if Redis is down the decision still stands
        # (robust=True) and the citizen sees the new status in My reports anyway.
        report_id = report.pk
        transaction.on_commit(lambda: send_report_status_push.delay(report_id), robust=True)
    return report
