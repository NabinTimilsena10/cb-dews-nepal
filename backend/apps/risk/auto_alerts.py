"""Automatic DRAFT alerts from the risk engine. They are never published here: an
authority must approve and publish them (decision D5).

Rules:
- Only HIGH and CRITICAL assessments make a draft.
- No duplicates: nothing is created if an open alert (DRAFT, APPROVED or PUBLISHED, not
  yet expired) exists for the same ward and hazard at the same or a higher level.
  SIMULATED alerts never block a real (AUTO_THRESHOLD) draft.
- If the level rises, the new draft supersedes the open alert. If that old alert is a
  draft the engine made itself, it is cancelled, so nobody approves the outdated one.
"""
from datetime import timedelta

from apps.alerts import services as alert_services
from apps.alerts.models import Alert
from apps.audit.models import log_action
from apps.monitoring.models import ReadingSource

from .models import LEVEL_RANK, Level

EXPIRES_AFTER = timedelta(hours=6)
OPEN_STATUSES = [Alert.Status.DRAFT, Alert.Status.APPROVED, Alert.Status.PUBLISHED]


def create_draft_if_needed(assessment):
    """Create a DRAFT alert for a HIGH or CRITICAL assessment, unless one is already open.
    Returns the new alert, or None."""
    if assessment.level not in (Level.HIGH, Level.CRITICAL):
        return None
    simulated = assessment.data_source == ReadingSource.SIMULATED
    open_alerts = Alert.objects.filter(
        wards=assessment.ward, hazard=assessment.hazard, status__in=OPEN_STATUSES,
        expires_at__gt=assessment.assessed_at,
    )
    if not simulated:
        open_alerts = open_alerts.exclude(source_type=Alert.SourceType.SIMULATED)
    strongest = max(open_alerts, key=lambda a: (LEVEL_RANK[a.severity], a.created_at), default=None)

    if strongest is not None and LEVEL_RANK[strongest.severity] >= LEVEL_RANK[assessment.level]:
        log_action(None, "risk.draft_skipped", assessment, {
            "reason": "an open alert at the same or a higher level exists",
            "level": assessment.level, "open_alert": strongest.pk, "open_alert_severity": strongest.severity,
        })
        return None

    alert = alert_services.create_alert(None, alert_data(assessment, supersedes=strongest))
    assessment.alert = alert
    assessment.save(update_fields=["alert"])
    log_action(None, "risk.draft_created", assessment, {
        "alert": alert.pk, "level": assessment.level, "data_source": assessment.data_source,
        "supersedes": strongest.pk if strongest else None,
    })
    if (
        strongest is not None
        and strongest.status == Alert.Status.DRAFT
        and strongest.created_by_id is None
        and strongest.risk_assessments.exists()
    ):
        alert_services.cancel_alert(
            strongest, None, f"Replaced by alert #{alert.pk}: the risk rose to {assessment.level}."
        )
    return alert


# --- Templates ---

HAZARD_NE = {"FLOOD": "बाढी", "LANDSLIDE": "पहिरो"}
LEVEL_NE = {"HIGH": "उच्च", "CRITICAL": "अति गम्भीर"}
METRIC_EN = {
    "RAIN_1H": "rain in the last 1 hour",
    "RAIN_3H": "rain in the last 3 hours",
    "RAIN_24H": "rain in the last 24 hours",
    "RAIN_72H": "rain in the last 72 hours",
    "RAIN_NEXT_6H": "forecast rain in the next 6 hours",
}
METRIC_NE = {
    "RAIN_1H": "पछिल्लो १ घण्टाको वर्षा",
    "RAIN_3H": "पछिल्लो ३ घण्टाको वर्षा",
    "RAIN_24H": "पछिल्लो २४ घण्टाको वर्षा",
    "RAIN_72H": "पछिल्लो ७२ घण्टाको वर्षा",
    "RAIN_NEXT_6H": "आगामी ६ घण्टाको अनुमानित वर्षा",
}
BASIS_EN = {
    ReadingSource.MODELLED: "modelled weather data (Open-Meteo), not measured rainfall",
    ReadingSource.SIMULATED: "SIMULATED demo data. This is NOT real rainfall",
}
BASIS_NE = {
    ReadingSource.MODELLED: "मौसम मोडेलको अनुमानित तथ्याङ्क (Open-Meteo, मापन गरिएको वर्षा होइन)",
    ReadingSource.SIMULATED: "अभ्यासका लागि बनाइएको नक्कली (SIMULATED) तथ्याङ्क (वास्तविक वर्षा होइन)",
}
INSTRUCTIONS = {
    ("FLOOD", "HIGH"): (
        "Stay away from rivers, streams and drains. Do not cross flowing water. Keep important "
        "documents, medicine and a torch ready. Be prepared to move to higher ground or the "
        "nearest evacuation centre.",
        "नदी, खोला र नालाबाट टाढा रहनुहोस्। बगिरहेको पानी नतर्नुहोस्। जरुरी कागजात, औषधि र टर्च "
        "तयार राख्नुहोस्। अग्लो ठाउँ वा नजिकको सुरक्षित आश्रयस्थलमा जान तयार रहनुहोस्।",
    ),
    ("FLOOD", "CRITICAL"): (
        "If you live near a river or in a low-lying area, move now to higher ground or the "
        "nearest evacuation centre. Do not cross flowing water. Help children, older people and "
        "people with disabilities. Follow instructions from local authorities.",
        "नदी किनार वा होचो ठाउँमा बस्नुहुन्छ भने अहिले नै अग्लो ठाउँ वा नजिकको सुरक्षित "
        "आश्रयस्थलमा जानुहोस्। बगिरहेको पानी नतर्नुहोस्। बालबालिका, वृद्धवृद्धा र अपाङ्गता भएका "
        "व्यक्तिलाई सहयोग गर्नुहोस्। स्थानीय अधिकारीको निर्देशन पालना गर्नुहोस्।",
    ),
    ("LANDSLIDE", "HIGH"): (
        "Watch for warning signs: new cracks in the ground or walls, tilting trees or poles, "
        "muddy water in streams, falling stones. Avoid steep slopes and the roads below them. "
        "Be ready to leave quickly.",
        "चेतावनीका संकेतमा ध्यान दिनुहोस्: जमिन वा भित्तामा नयाँ चिरा, ढल्किएका रुख वा पोल, "
        "खोलामा धमिलो पानी, ढुङ्गा खस्नु। भिरालो जमिन र त्यसमुनिका बाटोबाट टाढा रहनुहोस्। "
        "तुरुन्तै निस्कन तयार रहनुहोस्।",
    ),
    ("LANDSLIDE", "CRITICAL"): (
        "If you live on or below a steep slope, move now to a safer place or the nearest "
        "evacuation centre. Do not wait for the rain to stop. Avoid travelling on hill roads. "
        "Follow instructions from local authorities.",
        "भिरालो जमिनमा वा त्यसमुनि बस्नुहुन्छ भने अहिले नै सुरक्षित ठाउँ वा नजिकको सुरक्षित "
        "आश्रयस्थलमा जानुहोस्। वर्षा रोकिने पर्खाइ नगर्नुहोस्। पहाडी सडकमा यात्रा नगर्नुहोस्। "
        "स्थानीय अधिकारीको निर्देशन पालना गर्नुहोस्।",
    ),
}


def alert_data(assessment, supersedes=None):
    """The fields of the draft alert, in English and Nepali."""
    ward, hazard, level, source = assessment.ward, assessment.hazard, assessment.level, assessment.data_source
    simulated = source == ReadingSource.SIMULATED

    reasons_en = "; ".join(
        f"{METRIC_EN[t['metric']]}: {t['value']} mm ({level} from {t['threshold']} mm)" for t in assessment.triggered_by
    )
    reasons_ne = "; ".join(
        f"{METRIC_NE[t['metric']]}: {t['value']} मि.मि. ({LEVEL_NE[level]} तह {t['threshold']} मि.मि. देखि)"
        for t in assessment.triggered_by
    )
    title_en = f"{level} {hazard.lower()} risk: {ward.name_en}"
    title_ne = f"{ward.name_ne}: {HAZARD_NE[hazard]}को {LEVEL_NE[level]} जोखिम"
    if simulated:
        title_en = f"[SIMULATED] {title_en}"
        title_ne = f"[SIMULATED - अभ्यास] {title_ne}"
    instructions_en, instructions_ne = INSTRUCTIONS[(hazard, level)]

    return {
        "title_en": title_en,
        "title_ne": title_ne,
        "message_en": (
            f"Automatic warning from the CB-DEWS rainfall thresholds for {ward.name_en}. {reasons_en}. "
            f"This is based on {BASIS_EN[source]}. It is not an official DHM warning: follow DHM and "
            "local authorities."
        ),
        "message_ne": (
            f"{ward.name_ne} का लागि CB-DEWS को वर्षा सीमामा आधारित स्वचालित चेतावनी। {reasons_ne}। "
            f"यो {BASIS_NE[source]} मा आधारित छ। यो जल तथा मौसम विज्ञान विभाग (DHM) को आधिकारिक "
            "चेतावनी होइन: DHM र स्थानीय अधिकारीहरूको निर्देशन पालना गर्नुहोस्।"
        ),
        "instructions_en": instructions_en,
        "instructions_ne": instructions_ne,
        "hazard": hazard,
        "severity": level,
        "source_type": Alert.SourceType.SIMULATED if simulated else Alert.SourceType.AUTO_THRESHOLD,
        "source_name": "CB-DEWS threshold engine",
        "wards": [ward],
        "expires_at": assessment.assessed_at + EXPIRES_AFTER,
        "supersedes": supersedes,
    }
