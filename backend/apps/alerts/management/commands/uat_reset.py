"""Remove everything the user acceptance tests made (development only).

    docker compose exec backend python manage.py uat_reset                    # only shows what it would delete
    docker compose exec backend python manage.py uat_reset --confirm          # deletes it
    docker compose exec backend python manage.py uat_reset --confirm --keep-accounts

Deletes the UAT accounts and their alerts, deliveries, reports (with photos) and audit entries;
the SIMULATED automatic drafts, risk assessments and rain of the UAT ward; and the demo
evacuation centre. See apps/alerts/uat.py. Nothing real is touched; if a UAT account acted on
real data (approved a real alert, reviewed a real report) it stops and says which.
"""
from django.core.management.base import BaseCommand

from apps.alerts import uat

KINDS = ["accounts", "alerts", "deliveries", "reports", "centres", "assessments", "readings", "audit"]


class Command(BaseCommand):
    help = "Development only: delete all UAT test data and the UAT test accounts."

    def add_arguments(self, parser):
        parser.add_argument("--ward-number", type=int, default=uat.DEFAULT_WARD_NUMBER,
                            help=f"The ward uat_setup used (default {uat.DEFAULT_WARD_NUMBER}).")
        parser.add_argument("--confirm", action="store_true", help="Really delete (without it: only show counts).")
        parser.add_argument("--keep-accounts", action="store_true",
                            help="Delete the data but keep the accounts (e.g. between two testing days).")

    def handle(self, *args, **options):
        uat.require_debug()
        if not options["confirm"]:
            data = uat.uat_data(uat.uat_ward(options["ward_number"]))
            for kind in KINDS:
                self.stdout.write(f"  would delete {data[kind].count()} {kind}")
            for problem in uat.blockers(data):
                self.stdout.write(self.style.WARNING(f"  cannot delete: {problem}"))
            self.stdout.write("Nothing deleted. Run again with --confirm to delete.")
            return
        counts = uat.reset(options["ward_number"], options["keep_accounts"])
        self.stdout.write(self.style.SUCCESS(
            "Deleted " + ", ".join(f"{counts[kind]} {kind}" for kind in KINDS) + ". The risk engine ran again."
        ))
