"""Public API for the mobile app (no account needed):

    POST /api/devices/register/    {push_id, push_id_type, platform, language, ward_ids}
                                   -> 201 new, 200 updated
    POST /api/devices/unregister/  {push_id}  -> 204
Logged in:
    POST /api/devices/unlink/      {push_id}  -> 204   (on logout: the phone keeps its alerts but
                                                       stops getting this account's report updates)
"""
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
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
        """Subscribe this phone to push alerts for the chosen wards (create or update by push ID)."""
        body = DeviceRegisterSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        device, created = services.register_device(
            push_id=data["push_id"], push_id_type=data["push_id_type"], platform=data["platform"], language=data["language"], wards=data["ward_ids"],
            user=request.user if request.user.is_authenticated else None,
        )
        return Response(DeviceSerializer(device).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class UnlinkDeviceView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [DeviceIPThrottle]

    @extend_schema(request=DeviceUnregisterSerializer, responses={204: None})
    def post(self, request):
        """Unlink this phone from your account (call before logging out). Always 204."""
        body = DeviceUnregisterSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services.unlink_device(body.validated_data["push_id"], request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UnregisterDeviceView(DevicePublicView):
    @extend_schema(request=DeviceUnregisterSerializer, responses={204: None})
    def post(self, request):
        """Stop push alerts to this phone. Always 204, so nobody can test which IDs exist."""
        body = DeviceUnregisterSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services.unregister_device(body.validated_data["push_id"])
        return Response(status=status.HTTP_204_NO_CONTENT)
