"""Background jobs, run by the Celery worker. Celery Beat starts ingest_open_meteo every
15 minutes (see CELERY_BEAT_SCHEDULE in config/settings/base.py)."""
from celery import shared_task

from apps.risk.tasks import queue_risk_engine

from . import services


@shared_task
def ingest_open_meteo():
    """Download rainfall for all active points. Never raises; see services.ingest_open_meteo."""
    run = services.ingest_open_meteo()
    # Always, even after a failed download: then old data turns the levels to UNKNOWN.
    queue_risk_engine()
    return f"{run.status}: {run.records_saved} readings saved"
