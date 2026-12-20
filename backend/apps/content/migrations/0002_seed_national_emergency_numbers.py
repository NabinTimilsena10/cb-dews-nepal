"""Adds the verified national emergency numbers, each with its source.

Only these numbers, checked at the sources below on 2026-12-20. Do not add numbers from
memory: local Pokhara numbers are added later in the admin, after checking official sources.
"""
import datetime

from django.db import migrations

VERIFIED_ON = datetime.date(2026, 12, 20)

NCELL = (
    "Ncell emergency services page",
    "https://www.ncell.com.np/en/individual/emergency-services-information",
)
HOTLINE_1234 = (
    "Ministry of Home Affairs, reported by Republica",
    "https://myrepublica.nagariknetwork.com/news/"
    "disaster-related-hotline-number-1234-comes-into-operation-in-all-districts-34-45.html",
)

# (display order, phone, category, English name, Nepali name, source)
NUMBERS = [
    (10, "100", "POLICE", "Nepal Police", "नेपाल प्रहरी", NCELL),
    (20, "102", "AMBULANCE", "Ambulance", "एम्बुलेन्स", NCELL),
    (30, "101", "FIRE", "Fire brigade", "दमकल", NCELL),
    # 1234 replaced 1149 in July 2026. Calls go to the caller's district emergency operation centre.
    (
        40, "1234", "DISASTER",
        "Disaster hotline (district emergency operation centre)",
        "विपद् हेल्पलाइन (जिल्ला आपतकालीन कार्यसञ्चालन केन्द्र)",
        HOTLINE_1234,
    ),
    (50, "103", "TRAFFIC", "Traffic Police", "ट्राफिक प्रहरी", NCELL),
    (60, "104", "OTHER", "Missing child", "हराएका बालबालिका", NCELL),
]


def add_numbers(apps, schema_editor):
    EmergencyContact = apps.get_model("content", "EmergencyContact")
    for order, phone, category, name_en, name_ne, (source_name, source_url) in NUMBERS:
        EmergencyContact.objects.update_or_create(
            phone=phone,
            ward=None,
            defaults={
                "name_en": name_en,
                "name_ne": name_ne,
                "category": category,
                "source_name": source_name,
                "source_url": source_url,
                "verified_on": VERIFIED_ON,
                "display_order": order,
                "is_active": True,
            },
        )


def remove_numbers(apps, schema_editor):
    EmergencyContact = apps.get_model("content", "EmergencyContact")
    EmergencyContact.objects.filter(ward=None, phone__in=[n[1] for n in NUMBERS]).delete()


class Migration(migrations.Migration):
    dependencies = [("content", "0001_initial")]

    operations = [migrations.RunPython(add_numbers, remove_numbers)]
