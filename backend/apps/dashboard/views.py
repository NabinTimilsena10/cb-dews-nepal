"""Summaries for the authority dashboard (COORDINATOR, AUTHORITY and ADMIN; read only).

    GET /api/dashboard/overview/          alerts waiting for a decision, new hazard reports,
                                          data health, push and SMS stats
    GET /api/dashboard/rainfall/?ward=1   hourly rain (72 h back, 24 h ahead) + thresholds

The current risk per ward comes from the public /api/risk/current/.
"""
from collections import Counter
from datetime import timedelta

from django.conf import settings
from django.db.models import Max, Sum
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import IsStaffReader
from apps.alerts.models import Alert
from apps.geo.models import Ward
from apps.monitoring.models import IngestionRun, Reading
from apps.monitoring.services import last_updated
from apps.monitoring.views import run_json
from apps.notifications.models import AlertDelivery, Device, SmsRecipient
from apps.reports.models import HazardReport
from apps.risk.engine import thresholds_for
from apps.risk.models import Hazard, Threshold

DAY = timedelta(hours=24)
PAST_HOURS = 72
FORECAST_HOURS = 24
RECENT_FAILURES = 5  # how many failed downloads to list


class Overview(APIView):
    permission_classes = [IsStaffReader]

    @extend_schema(responses={200: OpenApiResponse(description="Counts for the overview page")})
    def get(self, request):
        now = timezone.now()
        return Response({
            "generated_at": now,
            "alerts": alert_counts(now),
            "reports": report_counts(),
            "ingestion": ingestion_health(now, request.user),
            "push_24h": push_stats(now),
            "sms_24h": sms_stats(now),
        })


def alert_counts(now):
    not_expired = Alert.objects.filter(expires_at__gt=now)
    return {
        # Drafts that can still be approved and published (an expired draft is useless).
        "drafts_awaiting": not_expired.filter(status=Alert.Status.DRAFT).count(),
        "drafts_expired": Alert.objects.filter(status=Alert.Status.DRAFT, expires_at__lte=now).count(),
        "approved_awaiting_publish": not_expired.filter(status=Alert.Status.APPROVED).count(),
        "active": Alert.objects.active().count(),
    }


def report_counts():
    """Citizen reports that still need staff: new ones, and ones someone has started reviewing."""
    counts = Counter(
        HazardReport.objects.filter(status__in=[HazardReport.Status.SUBMITTED, HazardReport.Status.UNDER_REVIEW])
        .values_list("status", flat=True)
    )
    return {
        "submitted": counts[HazardReport.Status.SUBMITTED],
        "under_review": counts[HazardReport.Status.UNDER_REVIEW],
    }


def ingestion_health(now, user):
    """The last download, and the downloads that failed (fully or partly) in the last 24 h:
    open problems (nobody has reviewed them yet: the red number) and reviewed ones
    (acknowledged by an AUTHORITY or ADMIN; kept, shown in a collapsed list)."""
    recent = IngestionRun.objects.filter(started_at__gte=now - DAY)
    by_status = Counter(recent.values_list("status", flat=True))
    failures = recent.filter(status__in=[IngestionRun.Status.FAILED, IngestionRun.Status.PARTIAL])
    open_ = failures.filter(acknowledged_at__isnull=True).order_by("-started_at")
    reviewed = failures.filter(acknowledged_at__isnull=False).select_related("acknowledged_by").order_by("-started_at")
    return {
        "last_run": run_json(IngestionRun.objects.order_by("-started_at").first()),
        "last_success_at": last_updated(),
        "runs_24h": sum(by_status.values()),
        "by_status_24h": {status: by_status[status] for status in IngestionRun.Status.values},
        "open_failures_24h": open_.count(),
        "recent_failures": [run_json(run) for run in open_[:RECENT_FAILURES]],
        "reviewed_failures_24h": reviewed.count(),
        "reviewed_failures": [run_json(run) for run in reviewed[:RECENT_FAILURES]],
        "can_acknowledge": user.role in (User.Role.AUTHORITY, User.Role.ADMIN),
    }


def push_stats(now):
    """Push deliveries created in the last 24 hours, by status."""
    counts = Counter(
        AlertDelivery.objects.filter(channel=AlertDelivery.Channel.PUSH, created_at__gte=now - DAY)
        .values_list("status", flat=True)
    )
    return {
        "sent": counts[AlertDelivery.Status.SENT],
        "failed": counts[AlertDelivery.Status.FAILED],
        "queued": counts[AlertDelivery.Status.QUEUED],
        "active_devices": Device.objects.filter(is_active=True).count(),
    }


def sms_stats(now):
    """SMS deliveries created in the last 24 hours, by status, and the SMS parts sent."""
    recent = AlertDelivery.objects.filter(channel=AlertDelivery.Channel.SMS, created_at__gte=now - DAY)
    counts = Counter(recent.values_list("status", flat=True))
    active = SmsRecipient.objects.filter(is_active=True)
    return {
        "sent": counts[AlertDelivery.Status.SENT],
        "failed": counts[AlertDelivery.Status.FAILED],
        "queued": counts[AlertDelivery.Status.QUEUED],
        "parts_sent": recent.filter(status=AlertDelivery.Status.SENT).aggregate(n=Sum("sms_parts"))["n"] or 0,
        "active_recipients": active.count(),
        "active_test_recipients": active.filter(is_test=True).count(),
        "provider": (settings.SMS_PROVIDER or "console").lower(),
    }


class RainfallQuerySerializer(serializers.Serializer):
    ward = serializers.PrimaryKeyRelatedField(queryset=Ward.objects.all(), help_text="Ward id")


class WardRainfall(APIView):
    """Hourly rainfall for one ward: the last 72 hours and the next 24 hours of forecast.

    One value per hour, source and kind (observed or forecast). With several monitoring
    points in the ward, the highest value is used, the same as the risk engine.
    "thresholds" = the active thresholds that apply to the ward (its own or the default).
    """

    permission_classes = [IsStaffReader]

    @extend_schema(parameters=[RainfallQuerySerializer], responses={200: OpenApiResponse(description="Series and thresholds")})
    def get(self, request):
        query = RainfallQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        ward = query.validated_data["ward"]
        now = timezone.now()

        readings = Reading.objects.filter(point__ward=ward, point__is_active=True)
        past = readings.filter(is_forecast=False, observed_at__gt=now - timedelta(hours=PAST_HOURS), observed_at__lte=now)
        future = readings.filter(is_forecast=True, observed_at__gt=now, observed_at__lte=now + timedelta(hours=FORECAST_HOURS))
        series = (
            (past | future)
            .values("observed_at", "source", "is_forecast")
            .annotate(rainfall_mm=Max("rainfall_mm"))
            .order_by("observed_at", "source")
        )
        active = list(Threshold.objects.filter(is_active=True))
        thresholds = [t for hazard in Hazard for t in thresholds_for(ward, hazard, active)]
        return Response({
            "ward": {"id": ward.pk, "name_en": ward.name_en, "name_ne": ward.name_ne},
            "now": now,
            "past_hours": PAST_HOURS,
            "forecast_hours": FORECAST_HOURS,
            "last_updated": last_updated(),
            "series": list(series),
            "thresholds": [
                {
                    "id": t.pk, "hazard": t.hazard, "metric": t.metric, "ward": t.ward_id,
                    "moderate_mm": t.moderate_mm, "high_mm": t.high_mm, "critical_mm": t.critical_mm,
                }
                for t in thresholds
            ],
        })
