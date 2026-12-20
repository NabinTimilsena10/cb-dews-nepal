"""API for alerts.

Public (no login):          GET /api/alerts/active/   GET /api/alerts/<id>/ (published only)
Dashboard readers           GET /api/alerts/ (all statuses)   GET /api/alerts/<id>/review/
(COORDINATOR, AUTHORITY, ADMIN; coordinators can only read)
AUTHORITY or ADMIN only:    POST /api/alerts/     PUT/PATCH /api/alerts/<id>/ (drafts only)
                            POST /api/alerts/<id>/approve/ | publish/ | cancel/

The views only check who is asking and translate errors; the rules are in services.py.
"""
from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError as DjangoValidationError
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.permissions import IsAuthorityOrAdmin, IsStaffReader
from apps.geo.models import Ward, wants_test_wards

from . import services
from .models import Alert
from .review import build_review
from .serializers import ActiveQuerySerializer, CancelSerializer, PublicAlertSerializer, StaffAlertSerializer

PUBLIC_ACTIONS = {"active", "retrieve"}
READ_ACTIONS = {"list", "review"}  # dashboard pages that only read


class AlertViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Alerts. Staff list can be filtered, e.g. ?status=DRAFT&severity=HIGH&wards=1 (newest first).

    ?view=open    drafts, approved and published alerts that have not expired (the dashboard default)
    ?view=history cancelled or expired alerts
    (no view: all alerts)
    """

    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["status", "severity", "hazard", "source_type", "wards"]

    def is_staff_user(self):
        """Dashboard users see every alert (drafts too) with the full staff fields."""
        return IsStaffReader().has_permission(self.request, self)

    def get_permissions(self):
        if self.action in PUBLIC_ACTIONS:
            return [AllowAny()]
        if self.action in READ_ACTIONS:
            return [IsStaffReader()]
        return [IsAuthorityOrAdmin()]

    def get_queryset(self):
        alerts = Alert.objects.prefetch_related("wards").select_related("created_by", "approved_by")
        if self.is_staff_user():
            if self.action == "list":
                return self.list_view(alerts)
            return alerts
        return alerts.filter(status=Alert.Status.PUBLISHED)  # the public never sees drafts

    def list_view(self, alerts):
        view = self.request.query_params.get("view", "")
        if view == "open":
            return alerts.open()
        if view == "history":
            return alerts.history()
        if view:
            raise ValidationError({"view": 'Use "open" or "history".'})
        return alerts

    def get_serializer_class(self):
        if self.action in PUBLIC_ACTIONS and not self.is_staff_user():
            return PublicAlertSerializer
        return StaffAlertSerializer

    # --- Public ---

    @extend_schema(
        parameters=[ActiveQuerySerializer],
        responses={200: PublicAlertSerializer(many=True), 400: OpenApiResponse(description="Bad ward/lat/lng")},
    )
    @action(detail=False, methods=["get"], filter_backends=[])
    def active(self, request):
        """Alerts in effect now. Optional: ?ward=<id>, or ?lat=..&lng=.. for the ward at that point.
        Alerts only for test wards are left out unless ?include_test=true."""
        query = ActiveQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data

        alerts = Alert.objects.active().prefetch_related("wards").order_by("-published_at")
        include_test = wants_test_wards(request)
        if not include_test:
            # Keep alerts that cover at least one real ward.
            alerts = alerts.filter(wards__in=Ward.objects.public()).distinct()
        if "ward" in params:
            alerts = alerts.filter(wards=params["ward"])
        elif "lat" in params:
            ward = Ward.containing(Point(params["lng"], params["lat"], srid=4326), include_test=include_test)
            # A point outside every pilot ward has no alerts from this system.
            alerts = alerts.filter(wards=ward) if ward else alerts.none()
        return Response(PublicAlertSerializer(alerts, many=True).data)

    # --- Staff: review page ---

    @extend_schema(responses={200: OpenApiResponse(description="Alert, why, deliveries and allowed actions")})
    @action(detail=True, methods=["get"])
    def review(self, request, pk=None):
        """Everything the dashboard's review page shows (see review.py)."""
        return Response(build_review(self.get_object(), request.user, self.get_serializer_context()))

    # --- Staff: drafts ---

    def perform_create(self, serializer):
        serializer.instance = self.run(services.create_alert, self.request.user, serializer.validated_data)

    def perform_update(self, serializer):
        serializer.instance = self.run(
            services.update_draft, serializer.instance, self.request.user, serializer.validated_data
        )

    # --- Staff: status changes ---

    @extend_schema(request=None, responses=StaffAlertSerializer)
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self.respond(self.run(services.approve_alert, self.get_object(), request.user))

    @extend_schema(request=None, responses=StaffAlertSerializer)
    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        return self.respond(self.run(services.publish_alert, self.get_object(), request.user))

    @extend_schema(request=CancelSerializer, responses=StaffAlertSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        body = CancelSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        alert = self.run(services.cancel_alert, self.get_object(), request.user, body.validated_data["reason"])
        return self.respond(alert)

    # --- Helpers ---

    def run(self, service, *args):
        """Call a service function; turn a broken rule into a 400 response with the reason."""
        try:
            return service(*args)
        except services.AlertError as error:
            raise ValidationError({"detail": str(error)})
        except DjangoValidationError as error:
            raise ValidationError(error.message_dict if hasattr(error, "error_dict") else error.messages)

    def respond(self, alert):
        return Response(StaffAlertSerializer(alert, context=self.get_serializer_context()).data)
