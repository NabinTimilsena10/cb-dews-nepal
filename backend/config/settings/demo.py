"""Demo settings: the laptop-over-Wi-Fi demonstration (docker compose --profile demo).

Like production (DEBUG off, gunicorn, collected static files served by nginx), but over
plain HTTP on a private local network, because a laptop on Wi-Fi has no domain name and so
no HTTPS certificate. Use it only on a trusted Wi-Fi or the laptop's own hotspot, never on
the internet. The real deployment uses prod.py (HTTPS only).

The addresses come from .env.demo, written by scripts/demo-start.ps1 from the laptop's
current Wi-Fi address, e.g. DJANGO_ALLOWED_HOSTS=192.168.1.95,localhost,127.0.0.1.
"""
from .base import *  # noqa: F403
from .base import REST_FRAMEWORK, env

# Fixed, not read from .env: visitors never see debug pages with code and settings.
DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")

# Plain HTTP on purpose (see above): no redirect to HTTPS, and the cookies must not be
# marked Secure, otherwise the browser would never send them back over http://.
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
WEB_REFRESH_COOKIE_SECURE = False

# Nginx is the one proxy in front of Django. It adds the visitor's address to
# X-Forwarded-For, so the rate limits count each phone separately (see base.py).
REST_FRAMEWORK = {**REST_FRAMEWORK, "NUM_PROXIES": 1}

# With DEBUG off, Django's default logging would hide server errors. Write them (and
# warnings) to the container output instead, readable with: docker compose logs demo-backend
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}
