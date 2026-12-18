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

from .models import EvacuationCentre, Ward
from .serializers import EvacuationCentreSerializer, LocateQuerySerializer, WardSerializer


class WardViewSet(viewsets.ReadOnlyModelViewSet):
    """Public, read-only list of wards as GeoJSON. Wards are managed in the Django admin."""

    queryset = Ward.objects.all()
    serializer_class = WardSerializer
    permission_classes = [AllowAny]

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
        """Find the ward that contains a point, e.g. ?lat=28.205&lng=83.975"""
        query = LocateQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)  # invalid values -> 400 with the reason
        # GeoJSON/GEOS order is (x=longitude, y=latitude).
        point = Point(query.validated_data["lng"], query.validated_data["lat"], srid=4326)

        ward = Ward.containing(point)
        if ward is None:
            raise Http404("No ward contains this point.")
        return Response(WardSerializer(ward).data)


class EvacuationCentreViewSet(viewsets.ModelViewSet):
    """Evacuation centres as GeoJSON. Anyone can read; AUTHORITY or ADMIN can change.

    Filter by ward with ?ward=<ward id>.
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
        if IsAuthorityOrAdmin().has_permission(self.request, self):
            return centres  # staff also see closed (inactive) centres
        return centres.filter(is_active=True)
