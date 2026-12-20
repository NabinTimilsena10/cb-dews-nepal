"""Public API for the mobile app (no account needed):

    POST /api/devices/register/    {push_id, push_id_type, platform, language, ward_ids}
                                   -> 201 new, 200 updated
    POST /api/devices/unregister/  {push_id}  -> 204
Logged in:
    POST /api/devices/unlink/      {push_id}  -> 204   (on logout: the phone keeps its alerts but
                                                       stops getting this account's report updates)
AUTHORITY or ADMIN only (phone numbers are personal data, so coordinators cannot read them):
    GET/POST /api/sms-recipients/          list (?is_active=true&is_test=true&wards=1) / add
    GET/PATCH/PUT /api/sms-recipients/<id>/ read / change (is_active=false switches one off)
    There is no DELETE: recipients are switched off, so the delivery history stays complete.
"""
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from apps.accounts.permissions import IsAuthorityOrAdmin
from apps.accounts.throttles import IPThrottle
from apps.audit.models import log_action

from . import services
from .models import SmsRecipient
from .serializers import DeviceRegisterSerializer, DeviceSerializer, DeviceUnregisterSerializer, SmsRecipientSerializer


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


class SmsRecipientViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """People who get alerts by SMS. Every change is written to the audit log (without the number)."""

    serializer_class = SmsRecipientSerializer
    permission_classes = [IsAuthorityOrAdmin]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["is_active", "is_test", "language", "wards"]
    pagination_class = None  # a pilot has a handful of recipients

    def get_queryset(self):
        return SmsRecipient.objects.select_related("added_by").prefetch_related("wards")

    def perform_create(self, serializer):
        recipient = serializer.save(added_by=self.request.user)
        log_action(self.request.user, "sms_recipient.create", recipient, {"is_test": recipient.is_test})

    def perform_update(self, serializer):
        before = serializer.instance.is_active
        recipient = serializer.save()
        action = "sms_recipient.update"
        if before != recipient.is_active:
            action = "sms_recipient.activate" if recipient.is_active else "sms_recipient.deactivate"
        log_action(self.request.user, action, recipient, {"fields": sorted(serializer.validated_data)})
