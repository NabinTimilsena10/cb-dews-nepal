"""Checks the data the app sends when it registers or unregisters for push alerts."""
from django.core.validators import RegexValidator
from rest_framework import serializers

from apps.accounts.models import User
from apps.geo.models import Ward

from .models import Device

MAX_WARDS = 10
# FCM tokens are long strings of letters, digits and a few symbols, with no spaces.
token_field = serializers.CharField(
    min_length=20, max_length=512,
    validators=[RegexValidator(r"^\S+$", "The token must not contain spaces.")],
)


class DeviceRegisterSerializer(serializers.Serializer):
    token = token_field
    platform = serializers.ChoiceField(choices=Device.Platform.choices)
    language = serializers.ChoiceField(choices=User.Language.choices)
    ward_ids = serializers.PrimaryKeyRelatedField(queryset=Ward.objects.all(), many=True, allow_empty=False)

    def validate_ward_ids(self, wards):
        wards = list(dict.fromkeys(wards))  # drop repeats, keep order
        if len(wards) > MAX_WARDS:
            raise serializers.ValidationError(f"Choose at most {MAX_WARDS} wards.")
        return wards


class DeviceUnregisterSerializer(serializers.Serializer):
    token = token_field


class DeviceSerializer(serializers.ModelSerializer):
    """What the API sends back. The token is not echoed: the app already has it."""

    ward_ids = serializers.PrimaryKeyRelatedField(source="wards", many=True, read_only=True)

    class Meta:
        model = Device
        fields = ["id", "platform", "language", "ward_ids", "is_active", "last_seen"]
