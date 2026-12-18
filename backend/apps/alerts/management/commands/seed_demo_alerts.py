"""python manage.py seed_demo_alerts [--hours 24]

Creates one published SIMULATED flood alert for "Demo Ward A", so the public alert
endpoints and the apps have something to show. It is clearly labelled as a demo.
Running it again while that demo alert is still active does nothing.
Load the wards first: python manage.py load_wards
"""
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.alerts import services
from apps.alerts.models import Alert
from apps.geo.models import Ward

WARD_NAME = "Demo Ward A"
DEMO = {
    "title_en": "[DEMO - NOT REAL] Flood alert for Demo Ward A",
    "title_ne": "[डेमो - वास्तविक होइन] डेमो वडा A का लागि बाढी चेतावनी",
    "message_en": "This is a SIMULATED alert used to test the system. It is not a real warning. "
    "There is no real flood risk behind this message.",
    "message_ne": "यो प्रणाली परीक्षणका लागि बनाइएको नक्कली (SIMULATED) चेतावनी हो। यो वास्तविक चेतावनी होइन। "
    "यस सन्देशको पछाडि बाढीको कुनै वास्तविक जोखिम छैन।",
    "instructions_en": "No action is needed. In a real flood: move to higher ground, keep away from "
    "rivers, and follow instructions from DHM and local authorities.",
    "instructions_ne": "केही गर्नु पर्दैन। वास्तविक बाढीमा: अग्लो ठाउँमा जानुहोस्, खोलानालाबाट टाढा रहनुहोस्, "
    "र जल तथा मौसम विज्ञान विभाग र स्थानीय निकायको निर्देशन पालना गर्नुहोस्।",
    "hazard": Alert.Hazard.FLOOD,
    "severity": Alert.Severity.MODERATE,
    "source_type": Alert.SourceType.SIMULATED,
    "source_name": "CB-DEWS demo data (simulated)",
}


class Command(BaseCommand):
    help = "Create one published SIMULATED (demo) flood alert for Demo Ward A."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=24, help="How long the demo alert stays active.")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["hours"] < 1:
            raise CommandError("--hours must be at least 1.")
        ward = Ward.objects.filter(name_en=WARD_NAME).first()
        if ward is None:
            raise CommandError(f'Ward "{WARD_NAME}" not found. Run: python manage.py load_wards')

        existing = Alert.objects.active().filter(wards=ward, title_en=DEMO["title_en"]).first()
        if existing:
            self.stdout.write(f"Demo alert already active (id {existing.id}, expires {existing.expires_at}).")
            return

        # user=None: done by the system. The audit log records it with no actor.
        expires = timezone.now() + timedelta(hours=options["hours"])
        alert = services.create_alert(None, {**DEMO, "wards": [ward], "expires_at": expires})
        services.approve_alert(alert, None)
        alert = services.publish_alert(alert, None)
        self.stdout.write(self.style.SUCCESS(f"Created SIMULATED demo alert id {alert.id} for {ward}."))
