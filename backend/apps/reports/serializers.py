"""Convert hazard reports to and from JSON for the API.

Three views of a report, from most to least private:
  StaffReportSerializer   dashboard (staff): everything except the reporter's phone, which only
                          the detail page shows (detail.py)
  MyReportSerializer      the citizen's own reports: no staff notes, no reviewer. Only the
                          reporter_message, which staff write for the citizen
  public GeoJSON          verified reports only (views.py): no reporter, no description, no photos
"""
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import serializers

from .models import HazardReport
from .photos import MAX_PHOTOS

# observed_at may be a little in the future (a phone's clock can be off), but not much.
CLOCK_TOLERANCE = timedelta(minutes=10)
MAX_AGE = timedelta(days=7)


class ReportCreateSerializer(serializers.Serializer):
    """POST /api/reports/ (multipart/form-data). Send each photo as a separate "photos" part."""

    hazard_type = serializers.ChoiceField(choices=HazardReport.HazardType.choices)
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)
    location_accuracy_m = serializers.FloatField(min_value=0, max_value=100_000, required=False, allow_null=True)
    location_adjusted = serializers.BooleanField(
        required=False, default=False, help_text="True if the reporter moved the pin away from the GPS point."
    )
    client_ref = serializers.UUIDField(
        required=False, allow_null=True,
        help_text="A random id made by the app. Sending the same one again returns the saved report (200).",
    )
    observed_at = serializers.DateTimeField(required=False, help_text="Default: now.")
    is_simulated = serializers.BooleanField(required=False, default=False, help_text="Demo / test report.")
    photos = serializers.ListField(
        child=serializers.FileField(allow_empty_file=False), required=False, max_length=MAX_PHOTOS,
        help_text="Up to 3 JPEG, PNG or WebP photos, 5 MB each.",
    )

    def validate_observed_at(self, value):
        now = timezone.now()
        if value > now + CLOCK_TOLERANCE:
            raise serializers.ValidationError("observed_at cannot be in the future.")
        if value < now - MAX_AGE:
            raise serializers.ValidationError("Reports must be about the last 7 days.")
        return value


def photo_urls(photo):
    """The API addresses of a photo (relative to the server). They need a login."""
    url = reverse("report-photo", kwargs={"pk": photo.report_id, "photo_id": photo.pk})
    return {"id": photo.pk, "url": url, "thumbnail_url": f"{url}?size=thumb", "width": photo.width, "height": photo.height}


class BaseReportSerializer(serializers.ModelSerializer):
    latitude = serializers.SerializerMethodField()
    longitude = serializers.SerializerMethodField()
    ward_name_en = serializers.CharField(source="ward.name_en", default=None, read_only=True)
    ward_name_ne = serializers.CharField(source="ward.name_ne", default=None, read_only=True)
    in_pilot_area = serializers.SerializerMethodField()

    def get_latitude(self, report) -> float:
        return report.location.y

    def get_longitude(self, report) -> float:
        return report.location.x

    def get_in_pilot_area(self, report) -> bool:
        return report.ward_id is not None


class MyReportSerializer(BaseReportSerializer):
    """A citizen's own report, as shown in their app."""

    photos = serializers.SerializerMethodField()

    class Meta:
        model = HazardReport
        fields = [
            "id", "hazard_type", "description", "latitude", "longitude", "location_accuracy_m",
            "location_adjusted", "ward", "ward_name_en", "ward_name_ne", "in_pilot_area", "observed_at", "status",
            "reporter_message", "reviewed_at", "is_simulated", "client_ref", "photos", "created_at",
        ]
        read_only_fields = fields

    def get_photos(self, report) -> list[dict]:
        return [photo_urls(p) for p in report.photos.all()]


class StaffReportSerializer(BaseReportSerializer):
    """One row of the dashboard's report list."""

    photo_count = serializers.SerializerMethodField()
    reporter_name = serializers.CharField(source="reporter.full_name", read_only=True)
    is_test_run = serializers.BooleanField(source="reporter.is_test_account", read_only=True)

    class Meta:
        model = HazardReport
        fields = [
            "id", "hazard_type", "description", "latitude", "longitude", "location_accuracy_m",
            "location_adjusted", "ward", "ward_name_en", "ward_name_ne", "in_pilot_area", "observed_at", "status",
            "is_simulated", "is_test_run", "reporter_name", "photo_count", "reviewed_at", "review_note",
            "reporter_message",
            "duplicate_of", "alert", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_photo_count(self, report) -> int:
        return len(report.photos.all())  # prefetched by the view: no extra query


REPORTER_MESSAGE_HELP = "Optional short reply the reporter sees in the app and in the push. Not public."


class NoteSerializer(serializers.Serializer):
    note = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)
    reporter_message = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=500, help_text=REPORTER_MESSAGE_HELP
    )


class RequiredNoteSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=2000, help_text="Why. Required. Staff only, never public.")
    reporter_message = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=500, help_text=REPORTER_MESSAGE_HELP
    )


class DuplicateSerializer(RequiredNoteSerializer):
    duplicate_of = serializers.PrimaryKeyRelatedField(
        queryset=HazardReport.objects.all(), help_text="The id of the report that this one repeats."
    )


class ReportPhotoQuerySerializer(serializers.Serializer):
    size = serializers.ChoiceField(choices=["full", "thumb"], required=False, default="full")


