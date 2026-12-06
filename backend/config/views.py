"""Project-wide views that do not belong to a specific app."""
import logging

from django.db import Error, connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@require_GET
def health(request):
    """Report whether the database is reachable and which PostGIS version it runs."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT PostGIS_Lib_Version()")
            postgis_version = cursor.fetchone()[0]
    except Error:
        # Full details go to the server log only, never to the public response.
        logger.exception("Health check failed")
        return JsonResponse(
            {"status": "error", "database": "unavailable", "postgis_version": None},
            status=503,
        )

    return JsonResponse(
        {"status": "ok", "database": "reachable", "postgis_version": postgis_version}
    )
