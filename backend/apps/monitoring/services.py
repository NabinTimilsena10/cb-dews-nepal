"""Saving readings (used by the Celery task, the simulate_rain command and the tests), and
acknowledging failed downloads (the dashboard's Data health card)."""
import logging

from django.db import transaction
from django.utils import timezone

from apps.audit.models import log_action

from . import openmeteo
from .models import MAX_RAINFALL_MM_PER_HOUR, IngestionRun, MonitoringPoint, Reading, ReadingSource

logger = logging.getLogger(__name__)


def is_valid_rainfall(value):
    """A real number of mm between 0 and the maximum. (bool is excluded: True is 1 in Python.)"""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 <= value <= MAX_RAINFALL_MM_PER_HOUR
    )


def save_readings(point, source, hours, now):
    """Insert or update readings in one query. hours = [(end of hour, mm), ...], already checked.
    Returns how many rows were written. Existing rows (same point, source, hour and
    is_forecast) get the new value; nothing is duplicated."""
    rows = [
        Reading(point=point, source=source, observed_at=when, rainfall_mm=float(mm), is_forecast=when > now)
        for when, mm in hours
    ]
    Reading.objects.bulk_create(
        rows,
        update_conflicts=True,
        unique_fields=["point", "source", "observed_at", "is_forecast"],
        update_fields=["rainfall_mm", "updated_at"],
    )
    return len(rows)


def ingest_open_meteo(now=None):
    """Download rainfall for every active point in a PILOT ward and record what happened in an
    IngestionRun. Points in the hidden TEST wards (Demo Ward A/B) are not downloaded: they
    only ever get SIMULATED rain (simulate_rain, e2e_check), so real weather for them would
    only cost Open-Meteo requests and add noise to the Data health page.

    Never raises: every problem is written to run.error, so a bad answer from
    Open-Meteo cannot crash the worker. Status: SUCCESS = everything saved,
    PARTIAL = something saved but a point or some values failed, FAILED = nothing saved.
    """
    run = IngestionRun.objects.create(source=ReadingSource.MODELLED)
    errors = []
    try:
        points = list(MonitoringPoint.objects.filter(is_active=True, ward__is_pilot=True))
        if not points:
            errors.append("No active monitoring points in the pilot wards. Run: python manage.py create_monitoring_points")
        for point in points:
            try:
                hours = openmeteo.fetch_hourly_precipitation(point.location.y, point.location.x)
                good = [(when, mm) for when, mm in hours if is_valid_rainfall(mm)]
                if len(good) < len(hours):
                    errors.append(f"{point.name}: skipped {len(hours) - len(good)} missing or impossible values.")
                with transaction.atomic():  # a database error undoes only this point
                    run.records_saved += save_readings(point, ReadingSource.MODELLED, good, now or timezone.now())
            except openmeteo.OpenMeteoError as error:
                errors.append(f"{point.name}: {error}")
            except Exception as error:  # unexpected: log the full details for the developer
                logger.exception("Ingestion failed for point %s", point.pk)
                errors.append(f"{point.name}: unexpected error: {error!r}")
    except Exception as error:
        logger.exception("Ingestion run %s failed", run.pk)
        errors.append(f"unexpected error: {error!r}")

    if not errors:
        run.status = IngestionRun.Status.SUCCESS
    elif run.records_saved:
        run.status = IngestionRun.Status.PARTIAL
    else:
        run.status = IngestionRun.Status.FAILED
    run.error = "\n".join(errors)
    run.finished_at = timezone.now()
    run.save()
    return run


def last_updated():
    """When rainfall data was last downloaded successfully (even partly), or None."""
    run = (
        IngestionRun.objects.filter(status__in=[IngestionRun.Status.SUCCESS, IngestionRun.Status.PARTIAL])
        .order_by("-finished_at")
        .first()
    )
    return run.finished_at if run else None


NOTE_MAX_LENGTH = 500


class AcknowledgeError(Exception):
    """A rule about acknowledging was broken. The message says which, in plain words."""


@transaction.atomic
def acknowledge_run(run, user, note=""):
    """Mark a FAILED or PARTIAL download as reviewed by [user] (an AUTHORITY or ADMIN, checked
    by the API). Nothing is deleted: the run stays on record with who, when and an optional
    note, and is written to the audit log. A run can be acknowledged only once."""
    run = IngestionRun.objects.select_for_update().get(pk=run.pk)  # two clicks at once: one wins
    if run.status not in (IngestionRun.Status.FAILED, IngestionRun.Status.PARTIAL):
        raise AcknowledgeError("Only failed or partly failed downloads can be acknowledged.")
    if run.acknowledged_at is not None:
        raise AcknowledgeError("This download problem has already been acknowledged.")
    note = (note or "").strip()
    if len(note) > NOTE_MAX_LENGTH:
        raise AcknowledgeError(f"The note can be at most {NOTE_MAX_LENGTH} characters.")
    run.acknowledged_at = timezone.now()
    run.acknowledged_by = user
    run.acknowledgement_note = note
    run.save(update_fields=["acknowledged_at", "acknowledged_by", "acknowledgement_note"])
    log_action(user, "ingestion.acknowledge", run, {
        "status": run.status, "started_at": run.started_at.isoformat(), "note": note,
        "by": user.full_name or user.phone,
    })
    return run
