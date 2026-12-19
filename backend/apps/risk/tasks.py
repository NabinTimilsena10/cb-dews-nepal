"""Background job for the risk engine. It is queued after every Open-Meteo download and
after every simulate_rain command (see queue_risk_engine)."""
from celery import shared_task
from django.db import transaction

from . import engine


@shared_task
def run_risk_engine():
    """Assess every pilot ward. Never raises; see engine.run."""
    assessments = engine.run()
    return f"{len(assessments)} assessments: " + ", ".join(
        f"{a.ward.name_en} {a.hazard} {a.level}" for a in assessments
    )


def queue_risk_engine():
    """Queue the engine once the current database transaction is saved, so it always sees
    the new readings. robust=True: if Redis is down the error is logged, nothing crashes."""
    transaction.on_commit(lambda: run_risk_engine.delay(), robust=True)
