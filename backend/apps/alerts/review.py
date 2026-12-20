"""Everything the dashboard's alert review page needs, in one answer:

- the alert itself (both languages) and its wards' names,
- who created and approved it (empty = the system, i.e. the threshold engine),
- which actions the current user may take now (services.allowed_actions),
- how many phones would get a push if it were published, per ward,
- how many SMS recipients would get an SMS, and how many SMS parts that is in total,
- how many push / SMS deliveries were SENT, FAILED or still QUEUED,
- for automatic drafts: WHY the engine made it (the risk assessment, the metrics it
  measured, the thresholds it crossed and the data source),
- for drafts made from a citizen report: which verified report(s) it came from.
"""
from collections import Counter

from apps.notifications import sms
from apps.notifications.models import AlertDelivery, Device
from apps.notifications.services import sms_recipients_for
from apps.risk.models import RiskAssessment, Threshold

from . import services
from .serializers import StaffAlertSerializer


def person(user):
    if user is None:
        return None
    return {"id": user.pk, "full_name": user.full_name, "role": user.role}


def build_review(alert, user, context=None):
    wards = list(alert.wards.all())
    return {
        "alert": StaffAlertSerializer(alert, context=context or {}).data,
        "wards": [{"id": w.pk, "name_en": w.name_en, "name_ne": w.name_ne} for w in wards],
        "created_by": person(alert.created_by),
        "approved_by": person(alert.approved_by),
        "allowed_actions": services.allowed_actions(alert, user),
        "target_devices": target_devices(wards),
        "target_sms": target_sms(alert, wards),
        "deliveries": delivery_counts(alert),
        "risk_assessments": why(alert),
        "superseded_by": list(alert.superseded_by.values_list("pk", flat=True)),
        "source_reports": list(alert.source_reports.values("id", "hazard_type", "status", "is_simulated")),
    }


def target_devices(wards):
    """Active phones that a push for these wards reaches (the same rule as deliver_push).
    A phone subscribed to two of the wards is counted once in total."""
    active = Device.objects.filter(is_active=True)
    return {
        "total": active.filter(wards__in=wards).distinct().count(),
        "by_ward": [
            {"ward": w.pk, "name_en": w.name_en, "name_ne": w.name_ne, "devices": active.filter(wards=w).count()}
            for w in wards
        ],
    }


def target_sms(alert, wards):
    """The SMS recipients a publish would reach (the same rule as deliver_sms, including
    "SIMULATED only to TEST recipients"), and the SMS parts their messages take in total.
    A recipient in two of the wards is counted once. "preview" is the text in each language,
    so staff can read the SMS before publishing."""
    recipients = list(sms_recipients_for(alert).prefetch_related("wards"))
    preview = []
    for language in ("en", "ne"):
        text = sms.build_alert_sms(alert, language, wards)
        size = sms.sms_size(text)
        preview.append({"language": language, "text": text, "parts": size.parts, "encoding": size.encoding})
    parts = {p["language"]: p["parts"] for p in preview}
    return {
        "total": len(recipients),
        "parts": sum(parts[r.language] for r in recipients),
        "test_only": alert.source_type == alert.SourceType.SIMULATED,
        "by_ward": [
            {
                "ward": w.pk, "name_en": w.name_en, "name_ne": w.name_ne,
                "recipients": sum(1 for r in recipients if w in r.wards.all()),
            }
            for w in wards
        ],
        "preview": preview,
    }


def delivery_counts(alert):
    """{"PUSH": {"SENT": 3, "FAILED": 0, "QUEUED": 0}, "SMS": {...}}"""
    counts = Counter(alert.deliveries.values_list("channel", "status"))
    return {
        channel: {status: counts[(channel, status)] for status in AlertDelivery.Status.values}
        for channel in AlertDelivery.Channel.values
    }


def why(alert):
    """The risk assessments that led to this alert (empty for alerts written by a person),
    each with the full threshold rows it was compared with."""
    assessments = list(RiskAssessment.objects.filter(alert=alert).select_related("ward"))
    ids = set().union(*(threshold_ids(a) for a in assessments))
    thresholds = {t.pk: t for t in Threshold.objects.filter(pk__in=ids)}
    return [
        {
            "id": a.pk,
            "ward": a.ward_id,
            "ward_name_en": a.ward.name_en,
            "ward_name_ne": a.ward.name_ne,
            "hazard": a.hazard,
            "level": a.level,
            "assessed_at": a.assessed_at,
            "data_source": a.data_source,
            "data_until": a.data_until,
            "metrics": a.metrics,
            "triggered_by": a.triggered_by,
            "thresholds": [
                threshold_json(thresholds[i]) for i in sorted(threshold_ids(a)) if i in thresholds
            ],
        }
        for a in assessments
    ]


def threshold_ids(assessment):
    return {t.get("threshold_id") for t in assessment.triggered_by} - {None}


def threshold_json(t):
    return {
        "id": t.pk, "hazard": t.hazard, "metric": t.metric, "ward": t.ward_id,
        "moderate_mm": t.moderate_mm, "high_mm": t.high_mm, "critical_mm": t.critical_mm, "notes": t.notes,
    }
