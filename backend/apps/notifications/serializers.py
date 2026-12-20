"""Checks the data the app sends when it registers or unregisters for push alerts, and the
SMS recipients staff add in the dashboard."""
import re

from django.core.validators import RegexValidator
from django.utils import timezone
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from apps.accounts.fields import validate_nepali_mobile
from apps.accounts.models import User
from apps.accounts.serializers import PhoneInputField
from apps.geo.models import Ward

from .models import Device, SmsRecipient, validate_mobile_prefix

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


class SmsRecipientSerializer(serializers.ModelSerializer):
    """An SMS recipient, as the dashboard reads and writes it (AUTHORITY / ADMIN only).
    +977 and spaces are accepted in the number and removed before it is checked and stored."""

    phone = PhoneInputField(
        max_length=20,
        validators=[
            validate_nepali_mobile, validate_mobile_prefix,
            UniqueValidator(SmsRecipient.objects.all(), message="An SMS recipient with this number already exists."),
        ],
    )
    wards = serializers.PrimaryKeyRelatedField(queryset=Ward.objects.all(), many=True, allow_empty=False)
    added_by_name = serializers.CharField(source="added_by.full_name", read_only=True, default=None)

    class Meta:
        model = SmsRecipient
        fields = [
            "id", "name", "phone", "language", "wards", "role_note", "consent_given_on", "is_test", "is_active",
            "added_by", "added_by_name", "created_at", "updated_at",
        ]
        read_only_fields = ["added_by", "created_at", "updated_at"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Write the person's name.")
        return value

    def validate_consent_given_on(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("The consent date cannot be in the future.")
        return value

    def validate_wards(self, wards):
        return list(dict.fromkeys(wards))
