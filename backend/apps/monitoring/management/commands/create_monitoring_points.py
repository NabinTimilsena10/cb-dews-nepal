"""python manage.py create_monitoring_points

Creates one monitoring point at the centre of each pilot ward. Running it again skips
wards that already have a point. Load the wards first: python manage.py load_wards

(A command is used instead of a data migration because wards are loaded by load_wards,
after the migrations have run, so a migration would find no wards on a new database.)
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.geo.models import Ward
from apps.monitoring.models import MonitoringPoint


class Command(BaseCommand):
    help = "Create one monitoring point at the centre of each pilot ward."

    @transaction.atomic
    def handle(self, *args, **options):
        wards = Ward.objects.filter(is_pilot=True)
        if not wards:
            self.stdout.write(self.style.WARNING("No pilot wards found. Run: python manage.py load_wards"))
            return
        created = 0
        for ward in wards:
            if ward.monitoring_points.exists():
                self.stdout.write(f"  skipped (already has a point): {ward.name_en}")
                continue
            # point_on_surface is always inside the ward, even for an oddly shaped ward
            # whose geometric centre (centroid) lies outside it.
            point = MonitoringPoint.objects.create(name=f"{ward.name_en} centre", location=ward.boundary.point_on_surface)
            created += 1
            self.stdout.write(f"  created: {point} at {point.location.y:.4f}, {point.location.x:.4f} (lat, lng)")
        self.stdout.write(self.style.SUCCESS(f"Monitoring points created: {created}."))
