"""API for weather monitoring data. Public and read-only, except acknowledging a failed
download (AUTHORITY or ADMIN, at the end of this file).

Every answer includes the Open-Meteo credit (required by its CC BY 4.0 licence) and
every reading includes its source (MODELLED or SIMULATED).
"""
from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAuthorityOrAdmin

from . import services
from .models import IngestionRun, MonitoringPoint
from .openmeteo import ATTRIBUTION
from .serializers import AcknowledgeSerializer, MonitoringPointSerializer, ReadingSerializer, ReadingsQuerySerializer


class MonitoringPointList(APIView):
    """Active monitoring points as a GeoJSON FeatureCollection, with "last_updated"
    (the last successful download) and the data attribution."""

    permission_classes = [AllowAny]

    @extend_schema(responses=MonitoringPointSerializer(many=True))
    def get(self, request):
        points = MonitoringPoint.objects.filter(is_active=True)
        data = MonitoringPointSerializer(points, many=True).data
        # Extra top-level members are allowed in GeoJSON (RFC 7946, "foreign members").
        data["last_updated"] = services.last_updated()
        data["attribution"] = ATTRIBUTION
        return Response(data)


class ReadingList(APIView):
    """Hourly rainfall for one point, oldest first, e.g. ?point=1&hours=24

    Returns the past readings of the last <hours> hours (is_forecast=false) and the
    forecast for the hours still to come (is_forecast=true). Old forecasts for hours that
    have already passed are left out, because the past readings replace them.
    """

    permission_classes = [AllowAny]

    @extend_schema(parameters=[ReadingsQuerySerializer], responses=ReadingSerializer(many=True))
    def get(self, request):
        query = ReadingsQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)  # bad or missing values -> 400 with the reason
        point, hours = query.validated_data["point"], query.validated_data["hours"]

        now = timezone.now()
        readings = point.readings.filter(observed_at__gt=now - timedelta(hours=hours))
        past = readings.filter(is_forecast=False, observed_at__lte=now)
        future = readings.filter(is_forecast=True, observed_at__gt=now)
        return Response({
            "point": point.pk,
            "hours": hours,
            "last_updated": services.last_updated(),
            "attribution": ATTRIBUTION,
            "readings": ReadingSerializer((past | future).order_by("observed_at", "source"), many=True).data,
        })


class AcknowledgeRun(APIView):
    """POST /api/monitoring/ingestion-runs/<id>/acknowledge/  {"note": "..."} (note optional)

    An AUTHORITY or ADMIN marks a failed download as reviewed. Nothing is deleted. 400 with
    the reason if the run did not fail or was acknowledged already."""

    permission_classes = [IsAuthorityOrAdmin]

    @extend_schema(request=AcknowledgeSerializer, responses=None)
    def post(self, request, pk):
        body = AcknowledgeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        run = get_object_or_404(IngestionRun, pk=pk)
        try:
            run = services.acknowledge_run(run, request.user, body.validated_data["note"])
        except services.AcknowledgeError as error:
            raise ValidationError({"detail": str(error)})
        return Response(run_json(run))


def run_json(run):
    """One download, as the dashboard shows it (also used by the overview)."""
    if run is None:
        return None
    by = run.acknowledged_by
    return {
        "id": run.pk, "source": run.source, "status": run.status, "started_at": run.started_at,
        "finished_at": run.finished_at, "records_saved": run.records_saved, "error": run.error,
        "acknowledged_at": run.acknowledged_at,
        "acknowledged_by": (by.full_name or by.phone) if by else None,
        "acknowledgement_note": run.acknowledgement_note,
    }
