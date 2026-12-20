"""Public, read-only API for safety content. No login needed.

The answers change rarely, so browsers and caches may keep them for a few minutes
(Cache-Control). The offline bundle also has a version (ETag): a phone that already has
this version gets "304 Not Modified" with no body.
"""
import hashlib
import json

from django.db.models import Max, Q
from django.utils import timezone
from django.utils.cache import patch_cache_control
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.geo.models import EvacuationCentre, Ward, wants_test_wards
from apps.geo.serializers import EvacuationCentreSerializer, WardSerializer

from .models import EmergencyContact, SafetyGuideline
from .serializers import EmergencyContactSerializer, SafetyGuidelineSerializer

CACHE_SECONDS = 5 * 60


def public_contacts(ward_id=None):
    """Active numbers. With a ward: the national numbers plus that ward's own."""
    contacts = EmergencyContact.objects.filter(is_active=True)
    if ward_id is not None:
        contacts = contacts.filter(Q(ward__isnull=True) | Q(ward_id=ward_id))
    return contacts


class CacheableMixin:
    """Lets browsers and shared caches keep the answer for CACHE_SECONDS."""

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        if response.status_code in (200, 304):
            patch_cache_control(response, public=True, max_age=CACHE_SECONDS)
        return response


@extend_schema(parameters=[OpenApiParameter("ward", int, description="Also include this ward's own numbers.")])
class ContactList(CacheableMixin, ListAPIView):
    """Emergency phone numbers, each with its source and the date it was verified.
    Without ?ward= every active number is listed; with ?ward=<id>, the national numbers
    plus that ward's own."""

    serializer_class = EmergencyContactSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        ward = self.request.query_params.get("ward")
        if ward is None:
            return public_contacts()
        if not ward.isdigit():
            raise ValidationError({"ward": "Must be a ward id (a whole number)."})
        return public_contacts(int(ward))


@extend_schema(
    parameters=[
        OpenApiParameter("hazard", str, enum=SafetyGuideline.Hazard.values),
        OpenApiParameter("phase", str, enum=SafetyGuideline.Phase.values),
    ]
)
class GuidelineList(CacheableMixin, ListAPIView):
    """Safety guidelines in Nepali and English, e.g. ?hazard=FLOOD&phase=BEFORE"""

    serializer_class = SafetyGuidelineSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        guidelines = SafetyGuideline.objects.all()
        for field, choices in (("hazard", SafetyGuideline.Hazard), ("phase", SafetyGuideline.Phase)):
            value = self.request.query_params.get(field)
            if value is None:
                continue
            if value not in choices.values:
                raise ValidationError({field: f"Must be one of {', '.join(choices.values)}."})
            guidelines = guidelines.filter(**{field: value})
        return guidelines


def build_bundle(include_test=False):
    """Everything the phone needs offline, plus a version that changes when anything changes.
    Test wards and their centres only with include_test (the app's test builds)."""
    contacts = public_contacts()
    guidelines = SafetyGuideline.objects.all()
    wards = Ward.objects.all() if include_test else Ward.objects.public()
    centres = EvacuationCentre.objects.filter(is_active=True).select_related("ward")
    if not include_test:
        centres = centres.exclude(ward__is_test=True)
    content = {
        "contacts": EmergencyContactSerializer(contacts, many=True).data,
        "guidelines": SafetyGuidelineSerializer(guidelines, many=True).data,
        "wards": WardSerializer(wards, many=True).data,
        "evacuation_centres": EvacuationCentreSerializer(centres, many=True).data,
    }
    # The newest change to any of the four lists (shown as "content updated").
    changed = [
        qs.aggregate(latest=Max("updated_at"))["latest"]
        for qs in (contacts, guidelines, wards, centres)
    ]
    changed = [time for time in changed if time is not None]
    # A hash of the content itself, so a deleted item also gives a new version.
    text = json.dumps(content, sort_keys=True, default=str, ensure_ascii=False)
    version = hashlib.sha256(text.encode()).hexdigest()[:16]
    return {
        "version": version,
        "updated_at": max(changed).isoformat() if changed else None,
        "generated_at": timezone.now().isoformat(),
        **content,
    }


class OfflineBundle(CacheableMixin, APIView):
    """Contacts, guidelines, wards and evacuation centres in one answer, for the phone to
    save and show without a connection. Send If-None-Match: "<version>" to get 304 if unchanged.
    ?include_test=true adds the test wards and their centres (for the app's test builds)."""

    permission_classes = [AllowAny]

    @extend_schema(
        responses=inline_serializer(
            "OfflineBundle",
            {
                "version": serializers.CharField(),
                "updated_at": serializers.DateTimeField(allow_null=True),
                "generated_at": serializers.DateTimeField(),
                "contacts": EmergencyContactSerializer(many=True),
                "guidelines": SafetyGuidelineSerializer(many=True),
                "wards": WardSerializer(many=True),
                "evacuation_centres": EvacuationCentreSerializer(many=True),
            },
        )
    )
    def get(self, request):
        bundle = build_bundle(include_test=wants_test_wards(request))
        etag = f'"{bundle["version"]}"'
        if etag in request.headers.get("If-None-Match", ""):
            response = Response(status=304)
        else:
            response = Response(bundle)
        response["ETag"] = etag
        return response
