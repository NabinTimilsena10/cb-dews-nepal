"""The risk engine: turns rainfall readings into a risk level for every pilot ward and hazard.
Test wards are assessed too (they are hidden from the public, but e2e_check and simulate_rain
need them).

How one ward is assessed:
1. Load the rainfall of the ward's active monitoring points (the last 3 days and the next hours).
2. For each data source on its own (MODELLED, SIMULATED) and each point, work out the metrics:
   RAIN_1H, RAIN_3H, RAIN_24H, RAIN_72H = rain in the 1/3/24/72 hours up to the latest
   reading, and RAIN_NEXT_6H = forecast rain in the 6 hours after it.
   A source counts only if its latest reading is less than FRESH_HOURS old.
   With several points in a ward, the highest value of each metric is used.
3. Compare the metrics with the active thresholds. The level is the highest one reached.
   No recent data, or no threshold that can be checked, gives UNKNOWN, never LOW.
4. Keep the more serious of the two sources. On a tie MODELLED wins, so demo data can
   never relabel a real warning as SIMULATED. If SIMULATED readings caused the level,
   the assessment's data_source is SIMULATED.
5. Save a RiskAssessment and, for HIGH or CRITICAL, maybe a DRAFT alert (auto_alerts.py).

Safe to run again and again: each run adds new assessments, and drafts are not duplicated.
"""
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.audit.models import log_action
from apps.geo.models import Ward
from apps.monitoring.models import Reading, ReadingSource

from . import auto_alerts
from .models import LEVEL_RANK, Hazard, Level, Metric, RiskAssessment, Threshold

logger = logging.getLogger(__name__)

# Readings older than this do not count (ingestion runs every 15 minutes).
FRESH_HOURS = 2
# Past rain: hours up to and including the latest reading.
PAST_WINDOWS = {Metric.RAIN_1H: 1, Metric.RAIN_3H: 3, Metric.RAIN_24H: 24, Metric.RAIN_72H: 72}
FORECAST_HOURS = 6  # RAIN_NEXT_6H
# MODELLED first: on a tie the first source is kept.
SOURCES = [ReadingSource.MODELLED, ReadingSource.SIMULATED]


def run(now=None):
    """Assess every pilot and test ward, for each hazard. Returns the new assessments. Never raises: a
    problem with one ward is logged and the other wards are still assessed."""
    now = now or timezone.now()
    thresholds = list(Threshold.objects.filter(is_active=True))
    assessments, errors = [], []
    for ward in Ward.objects.assessed():
        try:
            with transaction.atomic():
                # Lock the ward until this transaction ends, so two runs at the same time
                # cannot both create a draft for it: the second one waits and then sees it.
                Ward.objects.select_for_update().get(pk=ward.pk)
                for assessment in assess_ward(ward, thresholds, now):
                    auto_alerts.create_draft_if_needed(assessment)
                    assessments.append(assessment)
        except Exception as error:
            logger.exception("Risk assessment failed for ward %s", ward.pk)
            errors.append(f"{ward.name_en}: {error!r}")
    log_action(None, "risk.engine_run", None, {
        "results": [f"{a.ward.name_en} {a.hazard}: {a.level} ({a.data_source})" for a in assessments],
        "errors": errors,
    })
    return assessments


def assess_ward(ward, thresholds, now):
    """Save and return one RiskAssessment per hazard for the ward."""
    by_source = ward_metrics(ward, now)
    results = []
    for hazard in Hazard:
        rules = thresholds_for(ward, hazard, thresholds)
        level, triggers, source = Level.UNKNOWN, [], ReadingSource.MODELLED
        for candidate in SOURCES:
            if candidate not in by_source:
                continue
            candidate_level, candidate_triggers = evaluate(by_source[candidate]["metrics"], rules, candidate)
            if LEVEL_RANK[candidate_level] > LEVEL_RANK[level]:
                level, triggers, source = candidate_level, candidate_triggers, candidate
        results.append(RiskAssessment.objects.create(
            ward=ward,
            hazard=hazard,
            level=level,
            assessed_at=now,
            metrics={s: data["metrics"] for s, data in by_source.items()},
            triggered_by=triggers,
            data_source=source,
            data_until=by_source[source]["latest"] if level != Level.UNKNOWN else None,
        ))
    return results


def ward_metrics(ward, now):
    """{source: {"metrics": {metric: mm or None}, "latest": datetime}} for each source
    with recent data in the ward. One database query."""
    readings = Reading.objects.filter(
        point__ward=ward,
        point__is_active=True,
        observed_at__gt=now - timedelta(hours=max(PAST_WINDOWS.values()) + FRESH_HOURS),
        observed_at__lte=now + timedelta(hours=FORECAST_HOURS),
    ).only("point_id", "source", "observed_at", "rainfall_mm", "is_forecast")

    groups = {}  # (source, point id) -> readings
    for reading in readings:
        groups.setdefault((reading.source, reading.point_id), []).append(reading)

    by_source = {}
    for (source, _point), point_readings in groups.items():
        metrics, latest = point_metrics(point_readings, now)
        if metrics is None:
            continue
        if source not in by_source:
            by_source[source] = {"metrics": metrics, "latest": latest}
        else:  # another point in the same ward: keep the highest value of each metric
            best = by_source[source]
            best["metrics"] = {m: highest(best["metrics"][m], metrics[m]) for m in metrics}
            best["latest"] = max(best["latest"], latest)
    return by_source


def point_metrics(readings, now):
    """Metrics for ONE point and ONE source: ({metric: mm or None}, latest hour), or
    (None, None) if the point has no past reading in the last FRESH_HOURS."""
    past = [r for r in readings if not r.is_forecast and r.observed_at <= now]
    if not past:
        return None, None
    latest = max(r.observed_at for r in past)
    if latest <= now - timedelta(hours=FRESH_HOURS):
        return None, None

    metrics = {}
    for metric, hours in PAST_WINDOWS.items():
        start = latest - timedelta(hours=hours)
        metrics[metric] = total(r for r in past if start < r.observed_at <= latest)
    # Forecast for the hours after the latest reading. None if there is no forecast
    # (SIMULATED data never has one), so a RAIN_NEXT_6H rule is not checked.
    end = latest + timedelta(hours=FORECAST_HOURS)
    forecast = [r for r in readings if r.is_forecast and latest < r.observed_at <= end]
    metrics[Metric.RAIN_NEXT_6H] = total(forecast) if forecast else None
    return metrics, latest


def thresholds_for(ward, hazard, thresholds):
    """The active thresholds that apply to the ward: its own, or else the default."""
    chosen = {}
    for threshold in thresholds:
        if threshold.hazard != hazard or threshold.ward_id not in (None, ward.pk):
            continue
        if threshold.metric not in chosen or threshold.ward_id is not None:
            chosen[threshold.metric] = threshold
    return list(chosen.values())


def evaluate(metrics, thresholds, source):
    """(level, triggers): the highest level reached, and the rules that reached it."""
    checked = [(t, metrics[t.metric]) for t in thresholds if metrics.get(t.metric) is not None]
    if not checked:
        return Level.UNKNOWN, []
    results = [(t, value, t.level_for(value)) for t, value in checked]
    level = max((lvl for _t, _v, lvl in results), key=LEVEL_RANK.get)
    if level == Level.LOW:
        return level, []
    triggers = [
        {
            "rule": f"{t.hazard} {t.metric} >= {threshold_value(t, lvl)} mm is {lvl}",
            "metric": t.metric,
            "value": value,
            "threshold": threshold_value(t, lvl),
            "level": lvl,
            "data_source": source,
            "threshold_id": t.pk,
        }
        for t, value, lvl in results
        if lvl == level
    ]
    return level, triggers


def threshold_value(threshold, level):
    return {Level.MODERATE: threshold.moderate_mm, Level.HIGH: threshold.high_mm,
            Level.CRITICAL: threshold.critical_mm}[level]


def total(readings):
    # Rounded so that, for example, 0.1 + 0.2 is 0.3 and not 0.30000000000000004.
    return round(sum(r.rainfall_mm for r in readings), 2)


def highest(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return max(a, b)
