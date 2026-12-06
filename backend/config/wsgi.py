"""Entry point that a web server uses to talk to Django."""
import os

from django.core.wsgi import get_wsgi_application

# Defaults to the safe production settings. manage.py selects dev settings first.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_wsgi_application()
