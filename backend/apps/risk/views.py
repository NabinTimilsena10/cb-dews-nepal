"""Public, read-only API for risk levels. No login needed."""
from datetime import timedelta

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.geo.models import Ward, wants_test_wards
from apps.monitoring.services import last_updated

from .models import Hazard, Level, RiskAssessment
from .serializers import HistoryQuerySerializer, RiskAssessmentSerializer

NOTE = (
    "Automatic prototype assessment from rainfall thresholds. It is not an official warning: "
    "follow DHM and local authorities. UNKNOWN = no recent data. SIMULATED = demo data, not real."
)


class CurrentRisk(APIView):
    """The latest level for every pilot ward and hazard. A ward that has never been
    assessed is listed as UNKNOWN. last_updated = the last successful weather download.
    ?include_test=true adds the test wards (for the dashboard)."""

    permission_classes = [AllowAny]

    @extend_schema(responses=RiskAssessmentSerializer(many=True))
    def get(self, request):
        wards = Ward.objects.assessed() if wants_test_wards(request) else Ward.objects.filter(is_pilot=True)
        # DISTINCT ON (PostgreSQL): the newest row for each ward and hazard, in one query.
        latest = (
            RiskAssessment.objects.filter(ward__in=wards)
            .order_by("ward_id", "hazard", "-assessed_at", "-id")
            .distinct("ward_id", "hazard")
            .select_related("ward")
        )
        found = {(a.ward_id, a.hazard): RiskAssessmentSerializer(a).data for a in latest}
        results = []
        for ward in wards:
            for hazard in Hazard:
                results.append(found.get((ward.pk, hazard)) or {
                    "ward": ward.pk, "ward_name_en": ward.name_en, "ward_name_ne": ward.name_ne,
                    "hazard": hazard, "level": Level.UNKNOWN, "assessed_at": None, "data_source": None,
                    "data_until": None, "metrics": {}, "triggered_by": [],
                })
        return Response({"last_updated": last_updated(), "note": NOTE, "results": results})


class RiskHistory(APIView):
    """Assessments for one ward, oldest first, e.g. ?ward=1&hours=24"""

    permission_classes = [AllowAny]

    @extend_schema(parameters=[HistoryQuerySerializer], responses=RiskAssessmentSerializer(many=True))
    def get(self, request):
        query = HistoryQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)  # bad or missing values -> 400 with the reason
        ward, hours = query.validated_data["ward"], query.validated_data["hours"]
        assessments = (
            RiskAssessment.objects.filter(ward=ward, assessed_at__gt=timezone.now() - timedelta(hours=hours))
            .select_related("ward")
            .order_by("assessed_at", "hazard")
        )
        return Response({
            "ward": ward.pk,
            "hours": hours,
            "last_updated": last_updated(),
            "note": NOTE,
            "results": RiskAssessmentSerializer(assessments, many=True).data,
        })
