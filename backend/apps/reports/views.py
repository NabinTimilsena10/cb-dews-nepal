"""API for citizen hazard reports.

Any logged-in user:   POST /api/reports/                (multipart, with photos; 5 per hour; sent again
                                                         with the same client_ref -> 200, the saved one)
                      GET  /api/reports/mine/           (their own reports)
                      GET  /api/reports/<id>/photos/<photo id>/[?size=thumb]  (own reports; staff: all)
Public (no login):    GET  /api/reports/verified/       (GeoJSON, verified in the last 48 h; no
                                                         reporter, no description, no photos)
Dashboard readers     GET  /api/reports/                (filters below)
(COORDINATOR,         GET  /api/reports/<id>/           (detail with photos and duplicate hints)
AUTHORITY, ADMIN)
AUTHORITY or ADMIN:   POST /api/reports/<id>/start-review/ | verify/ | reject/ | mark-duplicate/ | withdraw/
                      POST /api/reports/<id>/create-alert/   (a DRAFT alert; never published here)

The views only check who is asking and translate errors; the rules are in services.py.
"""
from datetime import timedelta

import django_filters
from django.db import IntegrityError
from django.http import FileResponse, Http404
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from apps.accounts.permissions import IsAuthorityOrAdmin, IsStaffReader
from apps.alerts.serializers import StaffAlertSerializer
from apps.geo.models import wants_test_wards

from . import services
from .detail import build_detail
from .models import HazardReport
from .serializers import (
    DuplicateSerializer, MyReportSerializer, NoteSerializer, ReportCreateSerializer, ReportPhotoQuerySerializer,
    RequiredNoteSerializer, StaffReportSerializer,
)

PUBLIC_HOURS = 48


class ReportCreateThrottle(UserRateThrottle):
    """At most 5 new reports per hour per account (settings: DEFAULT_THROTTLE_RATES)."""

    scope = "report_create"


class ReportFilter(django_filters.FilterSet):
    """?status=SUBMITTED&hazard_type=FLOOD&ward=1&since=2026-12-01&until=2026-12-19
    ?outside=true for reports outside the pilot wards. Dates are Nepal dates of observed_at."""

    since = django_filters.DateFilter(field_name="observed_at", lookup_expr="date__gte")
    until = django_filters.DateFilter(field_name="observed_at", lookup_expr="date__lte")
    outside = django_filters.BooleanFilter(field_name="ward", lookup_expr="isnull")

    class Meta:
        model = HazardReport
        fields = ["status", "hazard_type", "ward", "is_simulated"]


class HazardReportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filter_backends = [DjangoFilterBackend]
    filterset_class = ReportFilter
    serializer_class = StaffReportSerializer

    def get_permissions(self):
        if self.action == "verified":
            return [AllowAny()]
        if self.action in ("create", "mine", "photo"):
            return [IsAuthenticated()]
        if self.action in ("list", "retrieve"):
            return [IsStaffReader()]
        return [IsAuthorityOrAdmin()]

    def get_throttles(self):
        if self.action == "create":
            return [ReportCreateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        reports = HazardReport.objects.select_related(
            "ward", "reporter", "reviewed_by", "duplicate_of__ward", "alert"
        ).prefetch_related("photos")
        if self.action == "photo" and not IsStaffReader().has_permission(self.request, self):
            return reports.filter(reporter=self.request.user)  # a citizen: only their own photos
        return reports

    # --- Citizens ---

    @extend_schema(request={"multipart/form-data": ReportCreateSerializer}, responses={201: MyReportSerializer})
    def create(self, request):
        body = ReportCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        photos = data.pop("photos", [])
        earlier = services.already_submitted(request.user, data.get("client_ref"))
        if earlier is not None:  # the app is retrying a report that did arrive: nothing new
            return Response(MyReportSerializer(earlier).data, status=status.HTTP_200_OK)
        try:
            report = self.run(services.submit_report, request.user, data, photos)
        except IntegrityError:  # two retries at the same moment: the other one saved it
            report = services.already_submitted(request.user, data.get("client_ref"))
            if report is None:
                raise
            return Response(MyReportSerializer(report).data, status=status.HTTP_200_OK)
        return Response(MyReportSerializer(report).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses=MyReportSerializer(many=True))
    @action(detail=False, methods=["get"], filter_backends=[])
    def mine(self, request):
        reports = HazardReport.objects.filter(reporter=request.user).select_related("ward").prefetch_related("photos")
        return Response(MyReportSerializer(reports, many=True).data)

    @extend_schema(parameters=[ReportPhotoQuerySerializer], responses={(200, "image/jpeg"): bytes})
    @action(detail=True, methods=["get"], url_path=r"photos/(?P<photo_id>\d+)", url_name="photo", filter_backends=[])
    def photo(self, request, pk=None, photo_id=None):
        """The cleaned JPEG (or ?size=thumb). Never public: staff, or the citizen who sent it."""
        query = ReportPhotoQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        report = self.get_object()
        photo = report.photos.filter(pk=photo_id).first()
        if photo is None:
            raise Http404("No such photo.")
        file = photo.thumbnail if query.validated_data["size"] == "thumb" else photo.image
        response = FileResponse(file.open("rb"), content_type="image/jpeg")
        response["Cache-Control"] = "private, max-age=3600"  # browsers may keep it; shared caches may not
        return response

    # --- Public ---

    @extend_schema(responses={200: OpenApiResponse(description="GeoJSON FeatureCollection of verified reports")})
    @action(detail=False, methods=["get"], filter_backends=[])
    def verified(self, request):
        """Reports VERIFIED by an authority and observed in the last 48 hours, as GeoJSON points.
        Only what the map needs: no reporter, no description, no photos, no staff notes."""
        since = timezone.now() - timedelta(hours=PUBLIC_HOURS)
        reports = HazardReport.objects.filter(status=HazardReport.Status.VERIFIED, observed_at__gte=since).order_by("-observed_at")
        if not wants_test_wards(request):  # reports in test wards only with ?include_test=true
            reports = reports.exclude(ward__is_test=True)
        features = [
            {
                "type": "Feature",
                "id": r.pk,
                # 4 decimals = about 11 m: enough for the map, without the reporter's exact spot.
                "geometry": {"type": "Point", "coordinates": [round(r.location.x, 4), round(r.location.y, 4)]},
                "properties": {
                    "hazard_type": r.hazard_type,
                    "observed_at": r.observed_at,
                    "verified_at": r.reviewed_at,
                    "ward": r.ward_id,
                    "is_simulated": r.is_simulated,
                },
            }
            for r in reports
        ]
        return Response({"type": "FeatureCollection", "hours": PUBLIC_HOURS, "features": features})

    # --- Staff ---

    @extend_schema(responses={200: OpenApiResponse(description="Report, photos, reporter, hints, allowed actions")})
    def retrieve(self, request, pk=None):
        return Response(build_detail(self.get_object(), request.user))

    @extend_schema(request=None, responses={200: OpenApiResponse(description="The report detail")})
    @action(detail=True, methods=["post"], url_path="start-review")
    def start_review(self, request, pk=None):
        return self.respond(self.run(services.start_review, self.get_object(), request.user))

    @extend_schema(request=NoteSerializer, responses={200: OpenApiResponse(description="The report detail")})
    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        body = self.body(NoteSerializer)
        return self.respond(self.run(services.verify_report, self.get_object(), request.user, body["note"], body["reporter_message"]))

    @extend_schema(request=RequiredNoteSerializer, responses={200: OpenApiResponse(description="The report detail")})
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        body = self.body(RequiredNoteSerializer)
        return self.respond(self.run(services.reject_report, self.get_object(), request.user, body["note"], body["reporter_message"]))

    @extend_schema(request=DuplicateSerializer, responses={200: OpenApiResponse(description="The report detail")})
    @action(detail=True, methods=["post"], url_path="mark-duplicate")
    def mark_duplicate(self, request, pk=None):
        body = self.body(DuplicateSerializer)
        report = self.run(
            services.mark_duplicate, self.get_object(), request.user, body["note"], body["duplicate_of"],
            body["reporter_message"],
        )
        return self.respond(report)

    @extend_schema(request=RequiredNoteSerializer, responses={200: OpenApiResponse(description="The report detail")})
    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        """Take back a verification made by mistake: VERIFIED -> REJECTED (note required)."""
        body = self.body(RequiredNoteSerializer)
        return self.respond(
            self.run(services.withdraw_verification, self.get_object(), request.user, body["note"], body["reporter_message"])
        )

    @extend_schema(request=None, responses={201: StaffAlertSerializer})
    @action(detail=True, methods=["post"], url_path="create-alert")
    def create_alert(self, request, pk=None):
        alert = self.run(services.create_draft_alert, self.get_object(), request.user)
        return Response(StaffAlertSerializer(alert).data, status=status.HTTP_201_CREATED)

    # --- Helpers ---

    def body(self, serializer_class):
        body = serializer_class(data=self.request.data)
        body.is_valid(raise_exception=True)
        return body.validated_data

    def run(self, service, *args):
        """Call a service function; turn a broken rule into a 400 response with the reason."""
        try:
            return service(*args)
        except services.ReportError as error:
            raise ValidationError({"detail": str(error)})

    def respond(self, report):
        return Response(build_detail(self.get_queryset().get(pk=report.pk), self.request.user))


