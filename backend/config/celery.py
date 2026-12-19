"""Celery: runs slow jobs (such as sending push notifications) in a separate "worker"
process, so a web request never waits for them.

Django puts a job on a queue in Redis (the "broker"); the worker container picks it up.
Start a worker with:  celery -A config worker -l info   (docker-compose does this).
"""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("cbdews")
# Read every Django setting that starts with CELERY_, e.g. CELERY_BROKER_URL.
app.config_from_object("django.conf:settings", namespace="CELERY")
# Find tasks.py in every installed app, e.g. apps/notifications/tasks.py.
app.autodiscover_tasks()
