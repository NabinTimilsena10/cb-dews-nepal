"""Run the risk engine now, in this process, and print the results. For demos and checks.

    python manage.py assess_risk

Normally the engine runs by itself (Celery) after each download and each simulate_rain.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.risk import engine


class Command(BaseCommand):
    help = "Run the risk engine once for every pilot ward and print the levels."

    def handle(self, *args, **options):
        for a in engine.run():
            line = f"{a.ward.name_en:<15} {a.hazard:<10} {a.level:<9} source={a.data_source}"
            if a.data_until:
                line += f"  data until {timezone.localtime(a.data_until):%Y-%m-%d %H:%M}"
            self.stdout.write(line)
            for trigger in a.triggered_by:
                self.stdout.write(f"    triggered by: {trigger['rule']} (value {trigger['value']} mm, {trigger['data_source']})")
            if a.alert_id:
                self.stdout.write(self.style.WARNING(f"    -> DRAFT alert #{a.alert_id} created (needs approval)"))
