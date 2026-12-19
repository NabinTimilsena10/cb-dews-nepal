"""Public API for the mobile app (no account needed):

    POST /api/devices/register/    {token, platform, language, ward_ids}  -> 201 new, 200 updated
    POST /api/devices/unregister/  {token}                                -> 204
"""
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from apps.accounts.throttles import IPThrottle

from . import services
from .serializers import DeviceRegisterSerializer, DeviceSerializer, DeviceUnregisterSerializer


class DeviceIPThrottle(IPThrottle):
    scope = "device_ip"


class OptionalJWTAuthentication(JWTAuthentication):
    """If the app sends a valid login token, the device is linked to that account.
    An expired or wrong token is ignored instead of refused, so a stale login can never
    stop someone from receiving alerts."""

    def authenticate(self, request):
        try:
            return super().authenticate(request)
        except (InvalidToken, AuthenticationFailed):
            return None


class DevicePublicView(APIView):
    authentication_classes = [OptionalJWTAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [DeviceIPThrottle]


class RegisterDeviceView(DevicePublicView):
    @extend_schema(request=DeviceRegisterSerializer, responses={200: DeviceSerializer, 201: DeviceSerializer})
    def post(self, request):
        """Subscribe this phone to push alerts for the chosen wards (create or update by token)."""
        body = DeviceRegisterSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        device, created = services.register_device(
            token=data["token"], platform=data["platform"], language=data["language"], wards=data["ward_ids"],
            user=request.user if request.user.is_authenticated else None,
        )
        return Response(DeviceSerializer(device).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class UnregisterDeviceView(DevicePublicView):
    @extend_schema(request=DeviceUnregisterSerializer, responses={204: None})
    def post(self, request):
        """Stop push alerts to this phone. Always 204, so nobody can test which tokens exist."""
        body = DeviceUnregisterSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services.unregister_device(body.validated_data["token"])
        return Response(status=status.HTTP_204_NO_CONTENT)
