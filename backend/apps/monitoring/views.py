"""Public, read-only API for weather monitoring data.

Every answer includes the Open-Meteo credit (required by its CC BY 4.0 licence) and
every reading includes its source (MODELLED or SIMULATED).
"""
from datetime import timedelta

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import MonitoringPoint
from .openmeteo import ATTRIBUTION
from .serializers import MonitoringPointSerializer, ReadingSerializer, ReadingsQuerySerializer
from .services import last_updated


class MonitoringPointList(APIView):
    """Active monitoring points as a GeoJSON FeatureCollection, with "last_updated"
    (the last successful download) and the data attribution."""

    permission_classes = [AllowAny]

    @extend_schema(responses=MonitoringPointSerializer(many=True))
    def get(self, request):
        points = MonitoringPoint.objects.filter(is_active=True)
        data = MonitoringPointSerializer(points, many=True).data
        # Extra top-level members are allowed in GeoJSON (RFC 7946, "foreign members").
        data["last_updated"] = last_updated()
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
            "last_updated": last_updated(),
            "attribution": ATTRIBUTION,
            "readings": ReadingSerializer((past | future).order_by("observed_at", "source"), many=True).data,
        })
