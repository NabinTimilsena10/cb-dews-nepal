"""Convert alerts to and from JSON for the API."""
from django.utils import timezone
from rest_framework import serializers

from apps.geo.models import Ward

from .models import Alert

CONTENT_FIELDS = [
    "title_en", "title_ne", "message_en", "message_ne", "instructions_en", "instructions_ne",
    "hazard", "severity", "source_type", "source_name", "source_url",
]


class PublicAlertSerializer(serializers.ModelSerializer):
    """What anyone can see. Always includes source_type, severity, both languages and expires_at."""

    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = Alert
        fields = ["id", *CONTENT_FIELDS, "wards", "published_at", "expires_at", "supersedes", "is_active"]
        read_only_fields = fields


class StaffAlertSerializer(serializers.ModelSerializer):
    """Full view for AUTHORITY and ADMIN users, and the fields they may write on a draft.

    Status and the who/when fields are read-only here: they change only through the
    approve, publish and cancel actions.
    """

    wards = serializers.PrimaryKeyRelatedField(queryset=Ward.objects.all(), many=True, allow_empty=False)
    is_active = serializers.BooleanField(read_only=True)
    is_test_run = serializers.SerializerMethodField()

    class Meta:
        model = Alert
        fields = [
            "id", *CONTENT_FIELDS, "wards", "expires_at", "supersedes", "status", "is_active", "is_test_run",
            "created_by", "approved_by", "approved_at", "published_at", "cancelled_reason",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "status", "created_by", "approved_by", "approved_at", "published_at",
            "cancelled_reason", "created_at", "updated_at",
        ]

    def get_is_test_run(self, alert) -> bool:
        """True when an automated test account (e2e_check, Playwright) created this alert."""
        return bool(alert.created_by and alert.created_by.is_test_account)

    def validate_expires_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("expires_at must be in the future.")
        return value

    def validate_source_type(self, value):
        # AUTO_THRESHOLD means "made by the threshold engine". A person cannot use that
        # label (decision D4: the source shown to the public must be true). An engine draft
        # keeps it when its text is edited.
        current = getattr(self.instance, "source_type", None)
        if value == Alert.SourceType.AUTO_THRESHOLD and current != Alert.SourceType.AUTO_THRESHOLD:
            raise serializers.ValidationError("Only the threshold engine creates AUTO_THRESHOLD alerts.")
        if current == Alert.SourceType.AUTO_THRESHOLD and value != current:
            raise serializers.ValidationError("The source of an automatic draft cannot be changed.")
        return value

    def validate_supersedes(self, value):
        if value is not None and self.instance is not None and value.pk == self.instance.pk:
            raise serializers.ValidationError("An alert cannot replace itself.")
        return value

    def validate(self, attrs):
        # On a partial edit (PATCH), fill in the fields that were not sent from the saved alert.
        def current(field):
            if field in attrs:
                return attrs[field]
            return getattr(self.instance, field, "")

        if current("source_type") == Alert.SourceType.OFFICIAL:
            errors = {}
            if not current("source_name").strip():
                errors["source_name"] = "Required when source_type is OFFICIAL."
            if not current("source_url").strip():
                errors["source_url"] = "Required when source_type is OFFICIAL."
            if errors:
                raise serializers.ValidationError(errors)
        return attrs


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(help_text="Why the alert is cancelled. Required.")


class ActiveQuerySerializer(serializers.Serializer):
    """Checks the optional ?ward= or ?lat=&lng= values of /api/alerts/active/."""

    ward = serializers.IntegerField(required=False, min_value=1, help_text="Ward id")
    lat = serializers.FloatField(required=False, min_value=-90, max_value=90, help_text="Latitude, e.g. 28.205")
    lng = serializers.FloatField(required=False, min_value=-180, max_value=180, help_text="Longitude, e.g. 83.975")

    def validate(self, attrs):
        if ("lat" in attrs) != ("lng" in attrs):
            raise serializers.ValidationError("Give both lat and lng, or neither.")
        if "ward" in attrs and "lat" in attrs:
            raise serializers.ValidationError("Use either ward or lat/lng, not both.")
        return attrs
