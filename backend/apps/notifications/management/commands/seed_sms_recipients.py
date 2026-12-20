"""python manage.py seed_sms_recipients

Adds two TEST SMS recipients with made-up numbers, so the SMS channel can be shown and checked
(e2e_check) with the console provider:

    9800000201  "TEST recipient 1 (fake number)"  English, Demo Ward A
    9800000202  "TEST recipient 2 (fake number)"  Nepali,  Demo Ward A and Demo Ward B

They are is_test=True, so they also get SIMULATED alerts. The numbers are not real people's;
the Sparrow provider refuses to send to them (sms.DEMO_NUMBERS), in case it is switched on.
Running it again changes nothing (and switches them back on if someone switched them off).
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.audit.models import log_action
from apps.geo.models import Ward
from apps.notifications.models import SmsRecipient
from apps.notifications.sms import DEMO_NUMBERS

ROLE_NOTE = "TEST - fake number, not a real person"
RECIPIENTS = [
    {"phone": "9800000201", "name": "TEST recipient 1 (fake number)", "language": "en", "wards": ["Demo Ward A"]},
    {"phone": "9800000202", "name": "TEST recipient 2 (fake number)", "language": "ne", "wards": ["Demo Ward A", "Demo Ward B"]},
]
assert {r["phone"] for r in RECIPIENTS} == DEMO_NUMBERS


class Command(BaseCommand):
    help = "Add two TEST SMS recipients with fake numbers (9800000201, 9800000202)."

    @transaction.atomic
    def handle(self, *args, **options):
        for data in RECIPIENTS:
            wards = list(Ward.objects.filter(name_en__in=data["wards"]))
            if len(wards) != len(data["wards"]):
                raise CommandError(f"Wards {data['wards']} not found. Run: python manage.py load_wards")
            recipient, created = SmsRecipient.objects.update_or_create(
                phone=data["phone"],
                defaults={
                    "name": data["name"], "language": data["language"], "role_note": ROLE_NOTE,
                    "is_test": True, "is_active": True,
                },
                create_defaults={
                    "name": data["name"], "language": data["language"], "role_note": ROLE_NOTE,
                    "is_test": True, "is_active": True, "consent_given_on": timezone.localdate(),
                },
            )
            recipient.wards.set(wards)
            if created:
                log_action(None, "sms_recipient.create", recipient, {"is_test": True, "seeded": True})
            state = "added" if created else "already there"
            self.stdout.write(f"{recipient} ({', '.join(data['wards'])}): {state}")
