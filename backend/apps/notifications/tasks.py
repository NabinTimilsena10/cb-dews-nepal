"""Background jobs, run by the Celery worker (see config/celery.py)."""
from celery import shared_task

from . import services

# Waits between tries: 30 s, 1, 2, 4 and 8 minutes (about 15 minutes in total).
RETRY_BASE_SECONDS = 30


@shared_task(bind=True, max_retries=5)
def send_alert_push(self, alert_id):
    """Push a published alert to subscribed devices. Queued by alerts/services.py when an
    alert is published. Deliveries that hit a temporary FCM error are tried again later;
    on the last try they are marked FAILED."""
    last_try = self.request.retries >= self.max_retries
    still_queued = services.deliver_push(alert_id, last_try=last_try)
    if still_queued:
        raise self.retry(countdown=RETRY_BASE_SECONDS * 2**self.request.retries)
