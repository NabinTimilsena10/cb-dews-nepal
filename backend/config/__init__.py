# Load Celery whenever Django starts, so tasks can be queued from views and services.
from .celery import app as celery_app

__all__ = ("celery_app",)
