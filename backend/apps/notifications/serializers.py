"""Checks the data the app sends when it registers or unregisters for push alerts."""
import re

from django.core.validators import RegexValidator
from rest_framework import serializers

from apps.accounts.models import User
from apps.geo.models import Ward

from .models import Device

MAX_WARDS = 10
# Any push ID: letters, digits and a few symbols, no spaces.
push_id_field = serializers.CharField(
    min_length=20, max_length=512,
    validators=[RegexValidator(r"^\S+$", "The push ID must not contain spaces.")],
)
# A Firebase Installation ID is always 22 URL-safe base64 characters.
FID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{22}$")


class DeviceRegisterSerializer(serializers.Serializer):
    push_id = push_id_field
    push_id_type = serializers.ChoiceField(choices=Device.PushIdType.choices)
    platform = serializers.ChoiceField(choices=Device.Platform.choices)
    language = serializers.ChoiceField(choices=User.Language.choices)
    ward_ids = serializers.PrimaryKeyRelatedField(queryset=Ward.objects.all(), many=True, allow_empty=False)

    def validate_ward_ids(self, wards):
        wards = list(dict.fromkeys(wards))  # drop repeats, keep order
        if len(wards) > MAX_WARDS:
            raise serializers.ValidationError(f"Choose at most {MAX_WARDS} wards.")
        return wards

    def validate(self, data):
        if data["push_id_type"] == Device.PushIdType.FID and not FID_PATTERN.match(data["push_id"]):
            raise serializers.ValidationError(
                {"push_id": "A Firebase Installation ID is 22 characters: letters, digits, - and _."}
            )
        return data


class DeviceUnregisterSerializer(serializers.Serializer):
    push_id = push_id_field


class DeviceSerializer(serializers.ModelSerializer):
    """What the API sends back. The push ID is not echoed: the app already has it."""

    ward_ids = serializers.PrimaryKeyRelatedField(source="wards", many=True, read_only=True)

    class Meta:
        model = Device
        fields = ["id", "push_id_type", "platform", "language", "ward_ids", "is_active", "last_seen"]
