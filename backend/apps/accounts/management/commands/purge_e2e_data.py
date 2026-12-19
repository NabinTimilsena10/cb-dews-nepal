"""Delete what the automated end-to-end tests left behind (development databases only).

    docker compose exec backend python manage.py purge_e2e_data             # only shows what it would delete
    docker compose exec backend python manage.py purge_e2e_data --confirm   # deletes it

It deletes ONLY data made by the automated test accounts (User.is_test_account = True, set by
e2e_check and e2e_citizen):
  - alerts those accounts created,
  - the push/SMS delivery records of those alerts,
  - hazard reports those accounts sent (always SIMULATED), with their photo files,
  - audit entries those accounts made, and audit entries about those alerts and reports.

It keeps the test accounts themselves, alerts made by anyone else (including drafts made by the
risk engine during a test), real readings and everything else. It refuses to run when DEBUG is
False, so it can never be used on the production database. The purge itself is written to the
audit log (as a system action) so it stays visible that data was removed.
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from apps.accounts.models import User
from apps.alerts.models import Alert
from apps.audit.models import AuditLog, log_action
from apps.notifications.models import AlertDelivery
from apps.reports.models import HazardReport, delete_reports


def e2e_data():
    """The querysets that a purge would delete."""
    accounts = User.objects.filter(is_test_account=True, is_superuser=False)
    alerts = Alert.objects.filter(created_by__in=accounts)
    alert_ids = [str(pk) for pk in alerts.values_list("pk", flat=True)]
    reports = HazardReport.objects.filter(reporter__in=accounts)
    report_ids = [str(pk) for pk in reports.values_list("pk", flat=True)]
    return {
        "accounts": accounts,
        "alerts": alerts,
        "deliveries": AlertDelivery.objects.filter(alert__in=alerts),
        "reports": reports,
        "audit": AuditLog.objects.filter(
            Q(actor__in=accounts)
            | Q(target_type=Alert._meta.label, target_id__in=alert_ids)
            | Q(target_type=HazardReport._meta.label, target_id__in=report_ids)
        ),
    }


def purge_e2e_data():
    """Delete the e2e test data and return how many rows of each kind were deleted."""
    if not settings.DEBUG:
        raise CommandError("purge_e2e_data only runs when DEBUG is True (development). Nothing was deleted.")
    with transaction.atomic():
        data = e2e_data()
        counts = {
            # Audit first (it is matched by alert id), then deliveries (they PROTECT their alert).
            "audit": data["audit"].delete()[0],
            "deliveries": data["deliveries"].delete()[0],
            "alerts": data["alerts"].count(),
            "reports": data["reports"].count(),
        }
        delete_reports(data["reports"])  # before the alerts; also deletes the photo files
        data["alerts"].delete()  # also removes the alert-ward links; returns those in its count too
        log_action(None, "e2e.purge", details={
            **counts, "accounts": list(data["accounts"].values_list("full_name", flat=True)),
        })
    return counts


class Command(BaseCommand):
    help = "Development only: delete alerts, deliveries, reports and audit entries made by the e2e test accounts."

    def add_arguments(self, parser):
        parser.add_argument("--confirm", action="store_true", help="Really delete (without it: only show counts).")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("purge_e2e_data only runs when DEBUG is True (development). Nothing was deleted.")
        data = e2e_data()
        names = ", ".join(f"{u.full_name} ({u.phone})" for u in data["accounts"]) or "none"
        self.stdout.write(f"Test accounts: {names}")
        if not options["confirm"]:
            for kind in ["alerts", "deliveries", "reports", "audit"]:
                self.stdout.write(f"  would delete {data[kind].count()} {kind}")
            self.stdout.write("Nothing deleted. Run again with --confirm to delete.")
            return
        counts = purge_e2e_data()
        self.stdout.write(self.style.SUCCESS(
            f"Deleted {counts['alerts']} alerts, {counts['deliveries']} deliveries, {counts['reports']} reports "
            f"and {counts['audit']} audit entries made by the e2e test accounts."
        ))
