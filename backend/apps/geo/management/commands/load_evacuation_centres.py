"""python manage.py load_evacuation_centres [path]   (default: data/demo_evacuation_centres.geojson)

Creates or updates evacuation centres from a GeoJSON file of Point features. A centre is
matched by name_en. Each centre's ward is worked out from its location (see models.py),
so load the wards first. If any feature is bad, nothing is saved.
"""
from django.contrib.gis.geos import Point
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geo.geojson import read_features
from apps.geo.models import EvacuationCentre

REQUIRED = ["name_en", "name_ne", "capacity", "data_source"]
OPTIONAL = ["facilities", "contact_phone", "is_active"]


class Command(BaseCommand):
    help = "Import evacuation centres from a GeoJSON file (Point features)."

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default="data/demo_evacuation_centres.geojson")

    @transaction.atomic
    def handle(self, *args, **options):
        created = updated = 0
        for number, (props, geometry) in enumerate(read_features(options["path"]), start=1):
            if not isinstance(geometry, Point):
                raise CommandError(f"Feature {number}: location must be a Point.")
            missing = [field for field in REQUIRED if field not in props]
            if missing:
                raise CommandError(f"Feature {number}: missing properties {missing}.")

            centre = EvacuationCentre.objects.filter(name_en=props["name_en"]).first() or EvacuationCentre()
            is_new = centre.pk is None
            for field in REQUIRED + OPTIONAL:
                if field in props:
                    setattr(centre, field, props[field])
            centre.location = geometry
            try:
                centre.full_clean()
            except ValidationError as error:
                raise CommandError(f"Feature {number}: {error.message_dict}")
            centre.save()
            created += is_new
            updated += not is_new
            ward = centre.ward or "NO WARD (outside every ward boundary)"
            self.stdout.write(f"  {'created' if is_new else 'updated'}: {centre} -> {ward}")

        self.stdout.write(self.style.SUCCESS(f"Centres created: {created}, updated: {updated}."))
