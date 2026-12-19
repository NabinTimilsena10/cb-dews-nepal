"""Everything that talks to the Open-Meteo weather API is in this file.

API documentation: https://open-meteo.com/en/docs
- Free for non-commercial use, no API key (limit: 10,000 calls per day).
- Data licence CC BY 4.0: wherever we show the data we must credit Open-Meteo.
- hourly "precipitation" = rain + showers + snow in mm, summed over the PRECEDING hour.
- With timezone=Asia/Kathmandu the times come as local clock times without an offset
  (e.g. "2026-12-19T14:00"); the offset is given once, in utc_offset_seconds.

Only Python's built-in urllib is used, so no extra package is needed.
"""
import json
from datetime import datetime, timedelta, timezone
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_URL = "https://api.open-meteo.com/v1/forecast"
TIMEZONE = "Asia/Kathmandu"
PAST_HOURS = 72  # the last 3 days
FORECAST_HOURS = 24  # the next day
# Tells Open-Meteo who is calling. No personal details on purpose.
USER_AGENT = "CB-DEWS-Nepal/0.1 (non-commercial student early-warning prototype)"
TIMEOUT_SECONDS = 15
TRIES = 3
BACKOFF_SECONDS = 2  # waits 2 s, then 4 s, between tries

# Shown next to the data in our API, as the CC BY 4.0 licence requires.
ATTRIBUTION = {
    "text": "Weather data by Open-Meteo.com",
    "url": "https://open-meteo.com/",
    "licence": "CC BY 4.0",
    "licence_url": "https://creativecommons.org/licenses/by/4.0/",
    "note": "MODELLED readings are weather-model estimates, not official DHM observations. "
    "SIMULATED readings are demo data and not real.",
}


class OpenMeteoError(Exception):
    """Downloading or reading Open-Meteo data failed. The message says why."""


def fetch_hourly_precipitation(lat, lng):
    """Hourly rainfall for one place: a list of (end of hour as aware datetime, mm or None)."""
    params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lng:.4f}",
        "hourly": "precipitation",
        "timezone": TIMEZONE,
        "past_hours": PAST_HOURS,
        "forecast_hours": FORECAST_HOURS,
        "precipitation_unit": "mm",
    }
    return parse_hourly(get_json(f"{API_URL}?{urlencode(params)}"))


def get_json(url):
    """GET a URL and decode the JSON. Tries again after network problems, timeouts and
    server errors (5xx, 429), waiting longer each time. A 4xx error is our mistake, so
    trying again would not help."""
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    problem = ""
    for attempt in range(1, TRIES + 1):
        try:
            with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return json.load(response)
        except HTTPError as error:  # must come before URLError, which it is a kind of
            problem = f"HTTP {error.code}: {error_reason(error)}"
            if error.code < 500 and error.code != 429:
                raise OpenMeteoError(problem)
        except (URLError, TimeoutError, ConnectionError) as error:
            problem = f"network error: {getattr(error, 'reason', error)}"
        except ValueError as error:  # includes json.JSONDecodeError
            raise OpenMeteoError(f"the answer was not valid JSON: {error}")
        if attempt < TRIES:
            sleep(BACKOFF_SECONDS * 2 ** (attempt - 1))
    raise OpenMeteoError(f"gave up after {TRIES} tries, last error: {problem}")


def error_reason(error):
    """Open-Meteo explains errors as {"error": true, "reason": "..."}."""
    try:
        return json.loads(error.read())["reason"]
    except Exception:
        return error.reason


def parse_hourly(data):
    """Turn the JSON answer into [(datetime, value), ...]. Values are checked later."""
    if not isinstance(data, dict):
        raise OpenMeteoError("unexpected answer: expected one location (a JSON object).")
    try:
        offset = timedelta(seconds=int(data["utc_offset_seconds"]))
        times = data["hourly"]["time"]
        values = data["hourly"]["precipitation"]
        unit = data["hourly_units"]["precipitation"]
    except (KeyError, TypeError, ValueError) as error:
        raise OpenMeteoError(f"the answer is missing or has a bad field: {error}")
    if unit != "mm":
        raise OpenMeteoError(f"precipitation unit is {unit!r}, expected 'mm'.")
    if not isinstance(times, list) or not isinstance(values, list) or len(times) != len(values):
        raise OpenMeteoError("hourly.time and hourly.precipitation do not match.")

    local = timezone(offset)
    hours = []
    for text, value in zip(times, values):
        try:
            when = datetime.fromisoformat(text).replace(tzinfo=local)
        except (TypeError, ValueError):
            raise OpenMeteoError(f"bad time in answer: {text!r}")
        hours.append((when, value))
    return hours
