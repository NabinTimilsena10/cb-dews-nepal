"""Starting thresholds (defaults for all wards). Running migrate again adds nothing twice,
and values changed later in the admin are never overwritten.

RAIN_1H values come from the Investigation Report. The RAIN_24H and RAIN_72H values for
LANDSLIDE are PLACEHOLDERS and inactive: replace them with validated values before
switching them on.
"""
from django.db import migrations

CAUTION = "Prototype assumption, must be validated with DHM/local data before real use."

THRESHOLDS = [
    # hazard, metric, moderate, high, critical, active, extra note
    ("FLOOD", "RAIN_1H", 25, 50, 75, True, "Values from the Investigation Report."),
    ("LANDSLIDE", "RAIN_1H", 25, 50, 75, True, "Values from the Investigation Report."),
    ("LANDSLIDE", "RAIN_24H", 75, 100, 150, False,
     "PLACEHOLDER values, not from the Investigation Report. Inactive until validated values are entered."),
    ("LANDSLIDE", "RAIN_72H", 100, 150, 200, False,
     "PLACEHOLDER values, not from the Investigation Report. Inactive until validated values are entered."),
]


def seed(apps, schema_editor):
    Threshold = apps.get_model("risk", "Threshold")
    for hazard, metric, moderate, high, critical, active, note in THRESHOLDS:
        Threshold.objects.get_or_create(
            ward=None, hazard=hazard, metric=metric,
            defaults={
                "moderate_mm": moderate, "high_mm": high, "critical_mm": critical,
                "is_active": active, "notes": f"{CAUTION} {note}",
            },
        )


class Migration(migrations.Migration):
    dependencies = [("risk", "0001_initial")]

    # Going back removes nothing: the table itself is dropped by undoing 0001.
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
