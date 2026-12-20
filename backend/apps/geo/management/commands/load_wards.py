"""python manage.py load_wards [path]   (default: data/demo_wards.geojson)

    python manage.py load_wards data/pokhara_wards_9_11.geojson   # the real pilot wards (OpenStreetMap)
    python manage.py load_wards                                   # the made-up TEST wards

Creates or updates wards from a GeoJSON file. Running it twice does not create duplicates:
a ward is matched by municipality + ward_number. If any feature is bad, nothing is saved.

Rules checked here:
- A ward that is not SIMULATED needs source_name, source_url and licence (we must say where
  a real boundary comes from and give the attribution its licence asks for).
- A test ward may not overlap a real ward, so a real place is never inside a made-up ward.
"""
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geo.geojson import read_features
from apps.geo.models import DataSource, EvacuationCentre, Ward
from apps.monitoring.models import MonitoringPoint

REQUIRED = ["name_en", "name_ne", "ward_number", "municipality", "is_pilot", "data_source"]
OPTIONAL = {"is_test": False, "source_name": "", "source_url": "", "licence": ""}
SOURCE_FIELDS = ["source_name", "source_url", "licence"]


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
            missing = [field for field in REQUIRED if field not in props]
            if missing:
                raise CommandError(f"Feature {number}: missing properties {missing}.")
            if props["data_source"] != DataSource.SIMULATED:
                missing = [field for field in SOURCE_FIELDS if not props.get(field)]
                if missing:
                    raise CommandError(f"Feature {number}: a real boundary needs {missing} (where it comes from).")

            ward = Ward.objects.filter(
                municipality=props["municipality"], ward_number=props["ward_number"]
            ).first() or Ward()
            is_new = ward.pk is None
            for field in REQUIRED:
                setattr(ward, field, props[field])
            for field, default in OPTIONAL.items():
                setattr(ward, field, props.get(field, default))
            ward.boundary = geometry
            try:
                ward.full_clean()  # checks lengths, numbers, links and data_source choices
            except ValidationError as error:
                raise CommandError(f"Feature {number}: {error.message_dict}")
            ward.save()
            created += is_new
            updated += not is_new
            self.stdout.write(f"  {'created' if is_new else 'updated'}: {ward}")

        for test_ward in Ward.objects.filter(is_test=True):
            overlapping = Ward.objects.public().filter(boundary__intersects=test_ward.boundary)
            overlapping = [w for w in overlapping if w.boundary.intersection(test_ward.boundary).area > 0]
            if overlapping:
                raise CommandError(
                    f"Test ward {test_ward.name_en} overlaps real ward(s) {[w.name_en for w in overlapping]}. "
                    "Move the test ward; nothing was saved."
                )

        # Boundaries may have moved, so recalculate which ward each centre and point is in.
        for centre in EvacuationCentre.objects.all():
            centre.save()
        for point in MonitoringPoint.objects.select_related("ward"):
            before = point.ward
            point.save()
            if point.ward != before:
                self.stdout.write(self.style.WARNING(f"  monitoring point {point} moved from ward {before} to {point.ward}"))

        self.stdout.write(self.style.SUCCESS(f"Wards created: {created}, updated: {updated}."))
