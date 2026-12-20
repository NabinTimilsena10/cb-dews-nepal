"""Turn contacts and guidelines into JSON for the API."""
from rest_framework import serializers

from .models import EmergencyContact, SafetyGuideline


class EmergencyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyContact
        fields = [
            "id", "name_en", "name_ne", "category", "phone", "ward",
            "source_name", "source_url", "verified_on", "display_order",
        ]


class SafetyGuidelineSerializer(serializers.ModelSerializer):
    class Meta:
        model = SafetyGuideline
        fields = [
            "id", "hazard", "phase", "title_en", "title_ne", "body_en", "body_ne",
            "source_name", "source_url", "is_prototype", "order", "version", "updated_at",
        ]
