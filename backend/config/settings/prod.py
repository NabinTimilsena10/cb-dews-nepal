"""Production settings: strict and HTTPS only."""
from .base import *  # noqa: F403
from .base import env

# Fixed, not read from .env, so debug pages can never be switched on by mistake.
DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
WEB_REFRESH_COOKIE_SECURE = True  # the dashboard login cookie is only sent over HTTPS
