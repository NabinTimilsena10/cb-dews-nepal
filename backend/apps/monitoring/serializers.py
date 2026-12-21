"""Convert monitoring points and readings to JSON for the API."""
from rest_framework import serializers
from rest_framework_gis.serializers import GeoFeatureModelSerializer

from .models import MonitoringPoint, Reading

MAX_HOURS = 168  # one week


class MonitoringPointSerializer(GeoFeatureModelSerializer):
    class Meta:
        model = MonitoringPoint
        geo_field = "location"
        fields = ["id", "name", "ward", "is_active"]


class ReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reading
        fields = ["observed_at", "rainfall_mm", "source", "is_forecast"]


class ReadingsQuerySerializer(serializers.Serializer):
    """Checks the ?point=..&hours=.. values of /api/monitoring/readings/."""

    point = serializers.PrimaryKeyRelatedField(
        queryset=MonitoringPoint.objects.all(), help_text="Monitoring point id"
    )
    hours = serializers.IntegerField(
        min_value=1, max_value=MAX_HOURS, default=24, help_text="How many past hours (1-168, default 24)"
    )


class AcknowledgeSerializer(serializers.Serializer):
    """Body of POST /api/monitoring/ingestion-runs/<id>/acknowledge/."""

    note = serializers.CharField(required=False, allow_blank=True, max_length=500, default="",
                                 help_text="Optional: what was found, e.g. \"laptop had no internet\".")
