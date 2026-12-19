"""Convert risk assessments to JSON for the public API."""
from rest_framework import serializers

from apps.geo.models import Ward

from .models import RiskAssessment

MAX_HOURS = 168  # one week


class RiskAssessmentSerializer(serializers.ModelSerializer):
    ward_name_en = serializers.CharField(source="ward.name_en", read_only=True)
    ward_name_ne = serializers.CharField(source="ward.name_ne", read_only=True)

    class Meta:
        model = RiskAssessment
        # The draft alert is not shown: drafts are internal until an authority publishes them.
        fields = [
            "ward", "ward_name_en", "ward_name_ne", "hazard", "level", "assessed_at",
            "data_source", "data_until", "metrics", "triggered_by",
        ]


class HistoryQuerySerializer(serializers.Serializer):
    """Checks the ?ward=..&hours=.. values of /api/risk/history/."""

    ward = serializers.PrimaryKeyRelatedField(queryset=Ward.objects.all(), help_text="Ward id")
    hours = serializers.IntegerField(
        min_value=1, max_value=MAX_HOURS, default=24, help_text="How many past hours (1-168, default 24)"
    )
