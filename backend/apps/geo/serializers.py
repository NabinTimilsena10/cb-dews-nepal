"""Convert wards and centres to and from GeoJSON for the API."""
from django.core.exceptions import ValidationError as ModelValidationError
from rest_framework import serializers
from rest_framework_gis.serializers import GeoFeatureModelSerializer

from .models import EvacuationCentre, Ward


class WardSerializer(GeoFeatureModelSerializer):
    class Meta:
        model = Ward
        geo_field = "boundary"
        fields = [
            "id", "name_en", "name_ne", "ward_number", "municipality", "is_pilot", "is_test", "data_source",
            "source_name", "source_url", "licence",
        ]


class EvacuationCentreSerializer(GeoFeatureModelSerializer):
    class Meta:
        model = EvacuationCentre
        geo_field = "location"
        fields = [
            "id", "name_en", "name_ne", "ward", "capacity", "facilities",
            "contact_phone", "is_active", "data_source", "source_name", "source_url", "verified_on",
        ]
        # ward is set from the location by the model, never by the client.
        read_only_fields = ["ward"]

    def validate(self, attrs):
        """The model's own rule (EvacuationCentre.clean): a centre that is not SIMULATED
        needs who verified it and when."""
        values = {f.name: getattr(self.instance, f.name) for f in EvacuationCentre._meta.fields} if self.instance else {}
        values.update(attrs)
        values.pop("id", None)
        values.pop("ward", None)
        try:
            EvacuationCentre(**values).clean()
        except ModelValidationError as error:
            raise serializers.ValidationError(error.message_dict)
        return attrs


class LocateQuerySerializer(serializers.Serializer):
    """Checks the ?lat=..&lng=.. values of /api/wards/locate/."""

    lat = serializers.FloatField(min_value=-90, max_value=90, help_text="Latitude, e.g. 28.205")
    lng = serializers.FloatField(min_value=-180, max_value=180, help_text="Longitude, e.g. 83.975")
