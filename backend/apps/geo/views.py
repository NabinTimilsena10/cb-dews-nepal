"""API views for wards and evacuation centres."""
from django.contrib.gis.geos import Point
from django.http import Http404
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.response import Response

from apps.accounts.permissions import IsAuthorityOrAdmin
from apps.audit.models import log_action

from .models import EvacuationCentre, Ward, wants_test_wards
from .serializers import EvacuationCentreSerializer, LocateQuerySerializer, WardSerializer


class WardViewSet(viewsets.ReadOnlyModelViewSet):
    """Public, read-only list of wards as GeoJSON. Wards are managed in the Django admin.
    Test wards are left out unless ?include_test=true."""

    serializer_class = WardSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Ward.objects.all() if wants_test_wards(self.request) else Ward.objects.public()

    @extend_schema(
        parameters=[LocateQuerySerializer],
        responses={
            200: WardSerializer,
            400: OpenApiResponse(description="lat or lng is missing or out of range"),
            404: OpenApiResponse(description="The point is not inside any ward"),
        },
    )
    @action(detail=False, methods=["get"])
    def locate(self, request):
        """Find the ward that contains a point, e.g. ?lat=28.214&lng=83.990 (test wards only
        with ?include_test=true)"""
        query = LocateQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)  # invalid values -> 400 with the reason
        # GeoJSON/GEOS order is (x=longitude, y=latitude).
        point = Point(query.validated_data["lng"], query.validated_data["lat"], srid=4326)

        ward = Ward.containing(point, include_test=wants_test_wards(request))
        if ward is None:
            raise Http404("No ward contains this point.")
        return Response(WardSerializer(ward).data)


class EvacuationCentreViewSet(viewsets.ModelViewSet):
    """Evacuation centres as GeoJSON. Anyone can read; AUTHORITY or ADMIN can change.

    Filter by ward with ?ward=<ward id>. Centres in test wards are left out unless
    ?include_test=true. A centre that is not SIMULATED needs source_name and verified_on.
    """

    serializer_class = EvacuationCentreSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["ward"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [AllowAny()]
        return [IsAuthorityOrAdmin()]

    def get_queryset(self):
        centres = EvacuationCentre.objects.select_related("ward")
        if self.request.method in SAFE_METHODS and not wants_test_wards(self.request):
            centres = centres.exclude(ward__is_test=True)
        if IsAuthorityOrAdmin().has_permission(self.request, self):
            return centres  # staff also see closed (inactive) centres
        return centres.filter(is_active=True)

    def perform_create(self, serializer):
        centre = serializer.save()
        log_action(self.request.user, "evacuation_centre.create", centre, {"data_source": centre.data_source})

    def perform_update(self, serializer):
        centre = serializer.save()
        log_action(self.request.user, "evacuation_centre.update", centre, {"fields": sorted(serializer.validated_data)})

    def perform_destroy(self, instance):
        log_action(self.request.user, "evacuation_centre.delete", instance, {"name_en": instance.name_en})
        instance.delete()
