"""Read a GeoJSON FeatureCollection file. Used by the load_* management commands."""
import json
from pathlib import Path

from django.conf import settings
from django.contrib.gis.geos import GEOSException, GEOSGeometry
from django.core.management.base import CommandError


def resolve_path(path):
    """Relative paths are taken from the backend/ folder, e.g. data/demo_wards.geojson."""
    path = Path(path)
    return path if path.is_absolute() else settings.BASE_DIR / path


def read_features(path):
    """Return a list of (properties, geometry) pairs. Raises CommandError if the file is bad."""
    path = resolve_path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CommandError(f"File not found: {path}")
    except json.JSONDecodeError as error:
        raise CommandError(f"{path} is not valid JSON: {error}")

    if data.get("type") != "FeatureCollection":
        raise CommandError(f"{path} must be a GeoJSON FeatureCollection.")

    features = []
    for number, feature in enumerate(data.get("features", []), start=1):
        try:
            # GeoJSON is always longitude/latitude on WGS84 (SRID 4326).
            geometry = GEOSGeometry(json.dumps(feature["geometry"]), srid=4326)
        except (KeyError, TypeError, ValueError, GEOSException) as error:
            raise CommandError(f"Feature {number} has an invalid geometry: {error}")
        features.append((feature.get("properties") or {}, geometry))
    return features
