"""Serializers check incoming JSON and decide which fields go in and out of the API."""
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .fields import normalise_phone, validate_nepali_mobile
from .models import User


class PhoneInputField(serializers.CharField):
    """Normalises the number before it is validated, so +977 formats are accepted."""

    def to_internal_value(self, data):
        return normalise_phone(super().to_internal_value(data))


class UserSerializer(serializers.ModelSerializer):
    """A user's own profile. Read-only fields are ignored if someone sends them."""

    class Meta:
        model = User
        fields = ["id", "phone", "full_name", "email", "role", "preferred_language", "is_staff"]
        read_only_fields = ["id", "phone", "role", "is_staff"]


class RegisterSerializer(serializers.ModelSerializer):
    phone = PhoneInputField(
        validators=[
            validate_nepali_mobile,
            UniqueValidator(
                User.objects.all(), message="A user with this phone number already exists."
            ),
        ]
    )
    # write_only: accepted as input, never sent back.
    password = serializers.CharField(
        write_only=True, max_length=128, trim_whitespace=False, style={"input_type": "password"}
    )

    class Meta:
        model = User
        fields = ["id", "phone", "full_name", "password", "preferred_language", "role"]
        read_only_fields = ["id", "role"]  # role is shown in the reply but cannot be chosen

    def validate(self, attrs):
        # The unsaved user lets Django reject passwords similar to the phone or name.
        user = User(phone=attrs["phone"], full_name=attrs["full_name"])
        try:
            validate_password(attrs["password"], user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data, role=User.Role.CITIZEN)


class LoginSerializer(TokenObtainPairSerializer):
    """Simple JWT checks the phone and password; we add the user's info to the reply.
    Used by the web dashboard login (web_auth.py); the app login adds a role check (views.py)."""

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class LoginResponseSerializer(serializers.Serializer):
    """Only used to describe the login reply in the API docs."""

    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()
