"""Settings shared by development and production."""
from datetime import timedelta
from pathlib import Path

import environ
from celery.schedules import crontab

# The backend/ folder.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Reads environment variables. Docker Compose fills them in from the .env file.
env = environ.Env()

# No default on purpose: Django refuses to start without it.
SECRET_KEY = env("DJANGO_SECRET_KEY")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",  # remembers cancelled refresh tokens
    "drf_spectacular",  # API documentation
    "rest_framework_gis",  # GeoJSON serializers
    "django_filters",  # ?field=value filtering in the API
    "corsheaders",  # CORS: which other websites may call the API from a browser
    # Our apps
    "apps.accounts",
    "apps.geo",
    "apps.audit",
    "apps.alerts",
    "apps.notifications",
    "apps.monitoring",
    "apps.risk",
    "apps.reports",
    "apps.content",
    "apps.dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Must come before CommonMiddleware so it can answer CORS checks (OPTIONS) first.
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",  # picks Nepali or English per request
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Other websites see only our origin (e.g. http://127.0.0.1:8000), never full page URLs.
# OpenStreetMap's tile servers require this Referer, otherwise the admin map shows
# "403 Access blocked". Django's default, "same-origin", sends no Referer to other sites.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# CORS: the React web app runs on another origin (e.g. http://localhost:5173 in development),
# so the browser asks Django whether it may read the API's answers. Only the origins listed
# in the CORS_ALLOWED_ORIGINS variable are allowed (comma-separated, exact, no trailing /).
# Empty (the default) = no other website is allowed.
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_URLS_REGEX = r"^/api/.*$"  # only the API, never the Django admin
# The dashboard login keeps its refresh token in a cookie (apps/accounts/web_auth.py), so
# those allowed origins may send cookies. All other endpoints ignore cookies (they use the
# Authorization header). Retry-After is exposed so the app can say "try again in 40 s".
CORS_ALLOW_CREDENTIALS = True
CORS_EXPOSE_HEADERS = ["Retry-After"]

# CSRF: requests that carry the login cookie must come from one of these origins and include
# the CSRF token. Default: the same list as CORS_ALLOWED_ORIGINS.
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=CORS_ALLOWED_ORIGINS)

# The web dashboard's refresh-token cookie (see apps/accounts/web_auth.py). httpOnly and
# SameSite=Lax are fixed in the code. Secure (HTTPS only) is switched on in prod.py.
# SameSite=Lax means the web app and the API must be on the same site in production
# (e.g. app.example.np and api.example.np, or one domain), as they are on localhost.
WEB_REFRESH_COOKIE_NAME = "cbdews_refresh"
WEB_REFRESH_COOKIE_PATH = "/api/auth/web/"  # the browser sends it nowhere else
WEB_REFRESH_COOKIE_SECURE = False
# A dashboard (web) login lasts at most one working day, counted from the login: refreshing
# does not extend it. The cookie itself is a browser-session cookie, so closing the browser
# also ends the session. The mobile app keeps REFRESH_TOKEN_LIFETIME (30 days, below).
WEB_SESSION_LIFETIME = timedelta(hours=8)

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": env("POSTGRES_DB"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env("POSTGRES_HOST"),
        "PORT": env.int("POSTGRES_PORT", default=5432),
        "OPTIONS": {"connect_timeout": 5},  # seconds
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Use our own user model (apps/accounts/models.py) instead of Django's default.
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        # Reject passwords that look like the user's own details.
        "OPTIONS": {"user_attributes": ["phone", "full_name", "email"]},
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    # API endpoints require login unless a view explicitly allows public access.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Rate limits, used by apps/accounts/throttles.py. The IP limits are higher because
    # many mobile users can share one IP address.
    "DEFAULT_THROTTLE_RATES": {
        "register_ip": "20/hour",
        "login_ip": "30/min",
        "login_phone": "5/min",
        "web_refresh_ip": "60/min",
        # The app re-registers its push token on start-up, and many phones share an IP.
        "device_ip": "120/hour",
        # Citizen hazard reports, counted per logged-in account (apps/reports/views.py).
        "report_create": "5/hour",
    },
    # 0 = no proxy in front of Django, so ignore the X-Forwarded-For header, which
    # attackers can fake. Change this if a proxy such as Nginx is added at deployment.
    "NUM_PROXIES": 0,
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),  # mobile app; web logins: WEB_SESSION_LIFETIME
    "ROTATE_REFRESH_TOKENS": True,  # each refresh also returns a new refresh token...
    "BLACKLIST_AFTER_ROTATION": True,  # ...and cancels the old one
    "UPDATE_LAST_LOGIN": True,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "CB-DEWS Nepal API",
    "DESCRIPTION": "Community-Based Disaster Early Warning System (prototype). "
    "Complements DHM, BIPAD and official authorities; does not replace them.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,  # do not list the schema endpoint itself in the docs
}

LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("ne", "नेपाली")]
USE_I18N = True

# Times are stored in UTC and displayed in Nepal time.
TIME_ZONE = "Asia/Kathmandu"
USE_TZ = True

# Alerts: when True, the person who created an alert cannot also approve it
# (a "four-eyes" check). Off by default because a small pilot may have only one officer.
ALERT_REQUIRE_SECOND_APPROVER = env.bool("ALERT_REQUIRE_SECOND_APPROVER", default=False)

# The dedicated test staff account used by "manage.py e2e_check" (never a personal account).
E2E_STAFF_PHONE = env("E2E_STAFF_PHONE", default="")
E2E_STAFF_PASSWORD = env("E2E_STAFF_PASSWORD", default="")

# Celery (background jobs). Redis holds the queue. Results are not stored: tasks write
# what happened to the database themselves (e.g. AlertDelivery rows).
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://redis:6379/0")
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# Celery Beat (the "beat" container) starts these jobs on a timetable.
CELERY_BEAT_SCHEDULE = {
    "ingest-open-meteo": {
        "task": "apps.monitoring.tasks.ingest_open_meteo",
        "schedule": crontab(minute="*/15"),  # at :00, :15, :30 and :45
        # If the worker is down, drop old jobs instead of running a pile of them later.
        "options": {"expires": 10 * 60},
    },
}

# Firebase Cloud Messaging: path (inside the container) to the service account JSON key.
# Empty or missing file = push is not sent and every delivery is marked FAILED with the reason.
FIREBASE_CREDENTIALS_FILE = env("FIREBASE_CREDENTIALS_FILE", default="")

# SMS (apps/notifications/sms.py). "console" = send nothing, only log the text and mark the
# delivery SENT as "console:<id>" (the default, safe for development and demos).
# "sparrow" = really send through Sparrow SMS (NOT yet tested with a real account).
SMS_PROVIDER = env("SMS_PROVIDER", default="console")
SPARROW_SMS_TOKEN = env("SPARROW_SMS_TOKEN", default="")
SPARROW_SMS_SENDER = env("SPARROW_SMS_SENDER", default="")
SPARROW_SMS_URL = env("SPARROW_SMS_URL", default="https://api.sparrowsms.com/v2/sms/")

# Uploaded files (hazard report photos). They are PRIVATE: there is no public MEDIA_URL.
# Only the API serves them, after checking who is asking (apps/reports/views.py).
# In Docker this is a named volume (docker-compose.yml), outside the code folder.
MEDIA_ROOT = env("MEDIA_ROOT", default=str(BASE_DIR / "media"))

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
