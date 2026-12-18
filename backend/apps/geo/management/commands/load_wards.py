"""python manage.py load_wards [path]   (default: data/demo_wards.geojson)

Creates or updates wards from a GeoJSON file. Running it twice does not create duplicates:
a ward is matched by municipality + ward_number. If any feature is bad, nothing is saved.
"""
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geo.geojson import read_features
from apps.geo.models import EvacuationCentre, Ward

FIELDS = ["name_en", "name_ne", "ward_number", "municipality", "is_pilot", "data_source"]


class Command(BaseCommand):
    help = "Import ward boundaries from a GeoJSON file (Polygon or MultiPolygon features)."

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default="data/demo_wards.geojson")

    @transaction.atomic
    def handle(self, *args, **options):
        created = updated = 0
        for number, (props, geometry) in enumerate(read_features(options["path"]), start=1):
            if isinstance(geometry, Polygon):
                geometry = MultiPolygon(geometry, srid=4326)
            if not isinstance(geometry, MultiPolygon) or not geometry.valid:
                raise CommandError(f"Feature {number}: boundary must be a valid (Multi)Polygon.")
            missing = [field for field in FIELDS if field not in props]
            if missing:
                raise CommandError(f"Feature {number}: missing properties {missing}.")

            ward = Ward.objects.filter(
                municipality=props["municipality"], ward_number=props["ward_number"]
            ).first() or Ward()
            is_new = ward.pk is None
            for field in FIELDS:
                setattr(ward, field, props[field])
            ward.boundary = geometry
            try:
                ward.full_clean()  # checks lengths, numbers and data_source choices
            except ValidationError as error:
                raise CommandError(f"Feature {number}: {error.message_dict}")
            ward.save()
            created += is_new
            updated += not is_new
            self.stdout.write(f"  {'created' if is_new else 'updated'}: {ward}")

        # Boundaries may have moved, so recalculate which ward each centre is in.
        for centre in EvacuationCentre.objects.all():
            centre.save()

        self.stdout.write(self.style.SUCCESS(f"Wards created: {created}, updated: {updated}."))
