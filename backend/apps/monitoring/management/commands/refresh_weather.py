"""Download the latest rainfall from Open-Meteo NOW, run the risk engine, and print the result.

    python manage.py refresh_weather

Used by scripts/demo-start.ps1, so a demo never starts with old data (e.g. after the laptop
was asleep). It does what Celery does every 15 minutes, but straight away, in this process:
1. one Open-Meteo download (services.ingest_open_meteo, recorded as an IngestionRun);
2. the risk engine, always, also after a failed download: then the old data correctly
   turns the levels to UNKNOWN instead of showing an old level as current.

Exit code 0 when readings were saved (SUCCESS or PARTIAL), 1 when the download FAILED.
"""
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.monitoring.models import IngestionRun, ReadingSource
from apps.monitoring.services import ingest_open_meteo
from apps.risk import engine


class Command(BaseCommand):
    help = "Download Open-Meteo rainfall now, run the risk engine, print the levels of the pilot wards."

    def handle(self, *args, **options):
        run = ingest_open_meteo()
        finished = timezone.localtime(run.finished_at).strftime("%Y-%m-%d %H:%M")
        if run.status == IngestionRun.Status.SUCCESS:
            self.stdout.write(self.style.SUCCESS(
                f"Weather download: OK, {run.records_saved} readings saved ({finished})"
            ))
        elif run.status == IngestionRun.Status.PARTIAL:
            self.stdout.write(self.style.WARNING(
                f"Weather download: PARTLY OK, {run.records_saved} readings saved ({finished}). Problems:"
            ))
            for line in run.error.splitlines():
                self.stdout.write(f"    {line}")
        else:
            self.stdout.write(self.style.ERROR(f"Weather download: FAILED, nothing saved ({finished})"))

        # Always assess, like the Celery task: after a failed download old data gives UNKNOWN.
        self.stdout.write("Risk levels now (pilot wards):")
        for a in engine.run():
            if not a.ward.is_pilot:
                continue  # hidden TEST wards are assessed too, but not part of the demo
            line = f"    {a.ward.name_en:<12} {a.hazard:<10} {a.level}"
            if a.data_source == ReadingSource.SIMULATED and a.level != "UNKNOWN":
                line += "  (SIMULATED demo data, not real)"
            self.stdout.write(line)
            if a.alert_id:
                self.stdout.write(self.style.WARNING(f"        -> DRAFT alert #{a.alert_id} (needs approval)"))

        if run.status == IngestionRun.Status.FAILED:
            # One reason is enough (usually every point fails the same way).
            problems = run.error.splitlines() or ["unknown reason"]
            reason = problems[0] + (f" (and {len(problems) - 1} more)" if len(problems) > 1 else "")
            raise CommandError(
                f"Could not download weather data from Open-Meteo: {reason}. "
                "Is the laptop connected to the internet? The levels above use the older data still "
                f"saved; they turn UNKNOWN once it is more than {engine.FRESH_HOURS} hours old."
            )
