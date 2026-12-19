"""Demo rainfall, for testing and presentations. It is NOT real data.

    python manage.py simulate_rain --ward 1 --mm-per-hour 40 --hours 6
        Saves SIMULATED readings of 40 mm for each of the last 6 hours at every active
        monitoring point in ward 1. Running it again replaces those values.

    python manage.py simulate_rain --clear            (all wards)
    python manage.py simulate_rain --clear --ward 1   (one ward)
        Deletes SIMULATED readings. Open-Meteo (MODELLED) readings are never touched.

Every run is written to the audit log, and the risk engine is queued afterwards so the
risk levels (and any automatic DRAFT alerts) follow the new data.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.audit.models import log_action
from apps.geo.models import Ward
from apps.monitoring.models import MAX_RAINFALL_MM_PER_HOUR, MonitoringPoint, Reading, ReadingSource
from apps.monitoring.services import save_readings
from apps.risk.tasks import queue_risk_engine

MAX_HOURS = 168  # one week


class Command(BaseCommand):
    help = "Insert (or --clear) SIMULATED rainfall readings for a ward. Demo data, not real."

    def add_arguments(self, parser):
        parser.add_argument("--ward", type=int, help="Ward id (see /api/wards/ or the admin).")
        parser.add_argument("--mm-per-hour", type=float, help="Rainfall for every hour, e.g. 40.")
        parser.add_argument("--hours", type=int, help=f"How many past hours to fill (1-{MAX_HOURS}).")
        parser.add_argument("--clear", action="store_true", help="Delete SIMULATED readings instead.")

    @transaction.atomic
    def handle(self, *args, **options):
        ward = None
        if options["ward"] is not None:
            ward = Ward.objects.filter(pk=options["ward"]).first()
            if ward is None:
                raise CommandError(f"There is no ward with id {options['ward']}.")
        if options["clear"]:
            self.clear(ward)
        else:
            self.simulate(ward, options["mm_per_hour"], options["hours"])
        queue_risk_engine()  # runs after this command's transaction is saved

    def simulate(self, ward, mm, hours):
        if ward is None or mm is None or hours is None:
            raise CommandError("Give --ward, --mm-per-hour and --hours (or use --clear).")
        if not 0 <= mm <= MAX_RAINFALL_MM_PER_HOUR:
            raise CommandError(f"--mm-per-hour must be between 0 and {MAX_RAINFALL_MM_PER_HOUR}.")
        if not 1 <= hours <= MAX_HOURS:
            raise CommandError(f"--hours must be between 1 and {MAX_HOURS}.")
        points = list(MonitoringPoint.objects.filter(ward=ward, is_active=True))
        if not points:
            raise CommandError(f"{ward.name_en} has no active monitoring point. Run: python manage.py create_monitoring_points")

        # Hours end on the hour in Nepal time (like Open-Meteo), e.g. 13:00, 14:00 local.
        now = timezone.localtime()
        last_hour = now.replace(minute=0, second=0, microsecond=0)
        hour_ends = [last_hour - timedelta(hours=i) for i in range(hours)]

        saved = sum(save_readings(point, ReadingSource.SIMULATED, [(h, mm) for h in hour_ends], now) for point in points)
        log_action(None, "monitoring.simulate_rain", ward, {"mm_per_hour": mm, "hours": hours, "readings": saved})
        self.stdout.write(self.style.WARNING(
            f"Saved {saved} SIMULATED readings ({mm} mm/hour for {hours} hours) in {ward.name_en}. "
            "This is demo data, not real rainfall. Remove it with: python manage.py simulate_rain --clear"
        ))

    def clear(self, ward):
        readings = Reading.objects.filter(source=ReadingSource.SIMULATED)
        if ward is not None:
            readings = readings.filter(point__ward=ward)
        deleted, _ = readings.delete()
        log_action(None, "monitoring.clear_simulated_rain", ward, {"deleted": deleted})
        where = ward.name_en if ward else "all wards"
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} SIMULATED readings ({where})."))
