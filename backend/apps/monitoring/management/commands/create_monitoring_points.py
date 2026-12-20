"""python manage.py create_monitoring_points

Creates one monitoring point in each pilot ward and each test ward. Running it again skips
wards that already have a point. Load the wards first: python manage.py load_wards

Where the point goes:
- Pokhara-9 and Pokhara-11: on the Seti River at Ramghat (see RIVER_POINTS and data/README.md),
  because flooding there comes from the Seti.
- Any other ward (e.g. the test wards): a point inside the ward, near its middle.

(A command is used instead of a data migration because wards are loaded by load_wards,
after the migrations have run, so a migration would find no wards on a new database.)
"""
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geo.models import Ward
from apps.monitoring.models import MonitoringPoint

POKHARA = "Pokhara Metropolitan City"

# (municipality, ward number) -> (name, latitude, longitude). Points on the OpenStreetMap line
# of the Seti Gandaki River (way 407691772) that lie inside the ward.
RIVER_POINTS = {
    (POKHARA, 9): ("Pokhara-9 Seti River at Ramghat", 28.21319, 83.99335),
    (POKHARA, 11): ("Pokhara-11 Seti River at Ramghat", 28.21589, 83.99520),
}


class Command(BaseCommand):
    help = "Create one monitoring point in each pilot ward and test ward."

    @transaction.atomic
    def handle(self, *args, **options):
        wards = Ward.objects.assessed()
        if not wards:
            self.stdout.write(self.style.WARNING("No pilot or test wards found. Run: python manage.py load_wards"))
            return
        created = 0
        for ward in wards:
            if ward.monitoring_points.exists():
                self.stdout.write(f"  skipped (already has a point): {ward.name_en}")
                continue
            known = RIVER_POINTS.get((ward.municipality, ward.ward_number))
            if known:
                name, lat, lng = known
                location = Point(lng, lat, srid=4326)
                if not ward.boundary.contains(location):
                    raise CommandError(f"{name} is not inside {ward.name_en}: check the boundary or RIVER_POINTS.")
            else:
                # point_on_surface is always inside the ward, even for an oddly shaped ward
                # whose geometric centre (centroid) lies outside it.
                name, location = f"{ward.name_en} centre", ward.boundary.point_on_surface
            point = MonitoringPoint.objects.create(name=name, location=location)
            created += 1
            self.stdout.write(f"  created: {point} at {point.location.y:.5f}, {point.location.x:.5f} (lat, lng) in {point.ward}")
        self.stdout.write(self.style.SUCCESS(f"Monitoring points created: {created}."))
