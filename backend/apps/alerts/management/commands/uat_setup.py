"""Prepare the SIMULATED demo scenario for one user acceptance test session (development only).

    docker compose exec backend python manage.py uat_setup
    docker compose exec backend python manage.py uat_setup --participants 15 --new-passwords

Run it before EVERY session. What it makes, and how a second run refreshes it, is explained in
apps/alerts/uat.py and docs/uat/README.md. Passwords are printed only when they are new: write
them on the facilitator's copy of the script, never on a participant's sheet.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.alerts import uat


class Command(BaseCommand):
    help = "Create (or refresh) the SIMULATED UAT scenario in Pokhara-9 and the UAT test accounts."

    def add_arguments(self, parser):
        parser.add_argument("--ward-number", type=int, default=uat.DEFAULT_WARD_NUMBER,
                            help=f"Pilot ward number (default {uat.DEFAULT_WARD_NUMBER}).")
        parser.add_argument("--participants", type=int, default=uat.DEFAULT_PARTICIPANTS,
                            help=f"Citizen accounts P01, P02, ... to have (default {uat.DEFAULT_PARTICIPANTS}).")
        parser.add_argument("--new-passwords", action="store_true",
                            help="Give the officer and the participant accounts new passwords.")

    def handle(self, *args, **options):
        r = uat.setup_scenario(options["ward_number"], options["participants"], options["new_passwords"])
        out = self.stdout.write
        local = timezone.localtime
        out(self.style.SUCCESS(f"UAT scenario ready in {r['ward'].name_en}. Everything is SIMULATED."))
        if r["cancelled"]:
            out(f"  Cancelled from the previous session: alerts {', '.join(f'#{pk}' for pk in r['cancelled'])}")
        out(f"  Prepared alert #{r['prepared'].pk} (APPROVED, publish it during citizen task 3), "
            f"expires {local(r['prepared'].expires_at):%H:%M}")
        out(f"  Automatic draft #{r['auto'].pk}: {r['auto'].title_en} (for officer task 1), "
            f"expires {local(r['auto'].expires_at):%H:%M}")
        out(f"  SIMULATED rain: {r['rain_mm']} mm in the last hour. The HIGH risk shows until "
            f"{local(r['risk_until']):%H:%M}; run uat_setup again before a session that ends later.")
        out(f"  Demo report #{r['report'].pk} (SUBMITTED, for officer task 2)")
        out(f"  Demo centre: {r['centre'].name_en}")
        out(f"  Officer login: {r['officer'].phone}" + (f"  password: {r['officer_password']}"
                                                         if "officer_password" in r else "  (password unchanged)"))
        first, last = r["participants"][0], r["participants"][-1]
        out(f"  Participant logins: {first.phone} (P01) to {last.phone} (P{len(r['participants']):02d})"
            + (f"  password: {r['participant_password']}" if "participant_password" in r else "  (password unchanged)"))
        out("When all sessions are finished: python manage.py uat_reset --confirm")
