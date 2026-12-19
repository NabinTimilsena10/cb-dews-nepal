"""Devices are now addressed by Firebase Installation ID (FID) instead of the deprecated
registration token. The old column is renamed (its values are kept), and rows that
already exist are marked TOKEN, because that is what they hold."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial")]

    operations = [
        migrations.RenameField("device", "fcm_token", "push_id"),
        migrations.AlterField(
            "device", "push_id", models.CharField(max_length=512, unique=True, verbose_name="push ID")
        ),
        # Existing rows get TOKEN; the model default for new rows is FID (next operation).
        migrations.AddField(
            "device", "push_id_type",
            models.CharField(
                choices=[("FID", "Firebase Installation ID"), ("TOKEN", "Registration token (deprecated)")],
                default="TOKEN", max_length=5, verbose_name="push ID type",
            ),
        ),
        migrations.AlterField(
            "device", "push_id_type",
            models.CharField(
                choices=[("FID", "Firebase Installation ID"), ("TOKEN", "Registration token (deprecated)")],
                default="FID", max_length=5, verbose_name="push ID type",
            ),
        ),
    ]
