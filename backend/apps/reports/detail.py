"""Everything the dashboard's report detail page needs, in one answer:

- the report, its photos and its ward (or "outside the pilot area"),
- the reporter's name and phone (staff only: the public never sees them),
- who reviewed it, and which report it duplicates / which reports duplicate it,
- duplicate hints (services.duplicate_hints),
- the alert made from it, if any,
- which actions the current user may take now (services.allowed_actions).
"""
from . import services
from .serializers import StaffReportSerializer, photo_urls


def person(user, with_phone=False):
    if user is None:
        return None
    data = {"id": user.pk, "full_name": user.full_name, "role": user.role}
    if with_phone:
        data["phone"] = user.phone
    return data


def short(report):
    return {
        "id": report.pk, "hazard_type": report.hazard_type, "status": report.status,
        "observed_at": report.observed_at, "is_simulated": report.is_simulated,
        "ward_name_en": report.ward.name_en if report.ward else None,
        "ward_name_ne": report.ward.name_ne if report.ward else None,
    }


def build_detail(report, user):
    alert = report.alert
    return {
        "report": StaffReportSerializer(report).data,
        "photos": [photo_urls(p) for p in report.photos.all()],
        "reporter": person(report.reporter, with_phone=True),
        "reviewed_by": person(report.reviewed_by),
        "duplicate_of": short(report.duplicate_of) if report.duplicate_of else None,
        "duplicates": [short(r) for r in report.duplicates.select_related("ward")],
        "duplicate_hints": [
            {**short(r), "distance_m": round(r.distance.m)} for r in services.duplicate_hints(report)
        ],
        "alert": (
            {"id": alert.pk, "status": alert.status, "title_en": alert.title_en, "title_ne": alert.title_ne,
             "source_type": alert.source_type}
            if alert else None
        ),
        "allowed_actions": services.allowed_actions(report, user),
        "duplicate_radius_m": services.DUPLICATE_RADIUS_M,
        "duplicate_window_hours": int(services.DUPLICATE_WINDOW.total_seconds() // 3600),
    }
