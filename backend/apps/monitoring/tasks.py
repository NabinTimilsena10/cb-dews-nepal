"""Background jobs, run by the Celery worker. Celery Beat starts ingest_open_meteo every
15 minutes (see CELERY_BEAT_SCHEDULE in config/settings/base.py)."""
from celery import shared_task

from . import services


@shared_task
def ingest_open_meteo():
    """Download rainfall for all active points. Never raises; see services.ingest_open_meteo."""
    run = services.ingest_open_meteo()
    return f"{run.status}: {run.records_saved} readings saved"
