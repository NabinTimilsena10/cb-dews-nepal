"""Everything about SMS text and SMS providers is in this file.

1. Counting SMS parts. A phone network carries a long SMS as several "parts", and each part
   is charged. How many characters fit in a part depends on the encoding:
     - GSM-7 (plain English letters, digits, common symbols): 160 in one SMS; a longer text is
       split into parts of 153 (7 are used to join the parts back together).
       A few symbols ( ^ { } \\ [ ] ~ | € ) take two places.
     - Unicode (UCS-2), needed for Nepali/Devanagari or any other character not in GSM-7:
       70 in one SMS; parts of 67. Emoji and other rare characters take two places.
2. The alert text for one recipient, short and in their language (kept within 2 parts).
3. Providers: "console" (default: sends nothing, only logs) and "sparrow" (Sparrow SMS, Nepal).
   settings.SMS_PROVIDER picks one. Tests replace the provider with a fake.
"""
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass

from django.conf import settings

from apps.alerts.models import Alert

logger = logging.getLogger(__name__)

# --- 1. Counting parts ---

# The GSM 03.38 basic character set (1 place each). "\n" and "\r" are part of it.
GSM7_BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
# The extension table: each needs an escape character first, so 2 places.
GSM7_EXTENDED = set("^{}\\[~]|€\f")

GSM7_SINGLE, GSM7_PART = 160, 153
UNICODE_SINGLE, UNICODE_PART = 70, 67
MAX_PARTS = 2  # what we aim for: longer texts are shortened (see build_alert_sms)


@dataclass(frozen=True)
class SmsSize:
    encoding: str  # "GSM-7" or "UCS-2"
    units: int  # places used: septets for GSM-7, 16-bit units for UCS-2
    parts: int


def is_gsm7(text):
    return all(ch in GSM7_BASIC or ch in GSM7_EXTENDED for ch in text)


def _units(ch, gsm):
    if gsm:
        return 2 if ch in GSM7_EXTENDED else 1
    return 2 if ord(ch) > 0xFFFF else 1  # outside the Basic Multilingual Plane = a surrogate pair


def sms_size(text):
    """How many parts this text needs. A two-place character is never split between parts,
    so the parts are filled one character at a time, as phones and networks do."""
    gsm = is_gsm7(text)
    single, per_part = (GSM7_SINGLE, GSM7_PART) if gsm else (UNICODE_SINGLE, UNICODE_PART)
    units = [_units(ch, gsm) for ch in text]
    total = sum(units)
    if total <= single:
        parts = 1 if text else 0
    else:
        parts, used = 1, 0
        for size in units:
            if used + size > per_part:
                parts, used = parts + 1, 0
            used += size
    return SmsSize("GSM-7" if gsm else "UCS-2", total, parts)


# --- 2. The alert text ---

SEVERITY_WORDS = {
    "en": {"LOW": "LOW", "MODERATE": "MODERATE", "HIGH": "HIGH", "CRITICAL": "CRITICAL"},
    "ne": {"LOW": "न्यून", "MODERATE": "मध्यम", "HIGH": "उच्च", "CRITICAL": "अति गम्भीर"},
}
HAZARD_WORDS = {
    "en": {"FLOOD": "flood", "LANDSLIDE": "landslide", "HEAVY_RAIN": "heavy rain", "OTHER": "hazard"},
    "ne": {"FLOOD": "बाढी", "LANDSLIDE": "पहिरो", "HEAVY_RAIN": "भारी वर्षा", "OTHER": "विपद्"},
}
# One short, safe action per hazard. The full instructions are in the app and on the website.
ACTIONS = {
    "en": {
        "FLOOD": "Move to higher ground.",
        "LANDSLIDE": "Move away from steep slopes.",
        "HEAVY_RAIN": "Keep away from rivers and slopes.",
        "OTHER": "Stay alert.",
    },
    "ne": {
        "FLOOD": "अग्लो ठाउँमा जानुहोस्।",
        "LANDSLIDE": "भिरालो ठाउँबाट टाढा जानुहोस्।",
        "HEAVY_RAIN": "खोला र भिरबाट टाढा रहनुहोस्।",
        "OTHER": "सतर्क रहनुहोस्।",
    },
}
TEMPLATES = {
    "en": "{demo}[CB-DEWS] {severity} {hazard} risk: {wards}. {action} Follow DHM/local authorities.",
    "ne": "{demo}[CB-DEWS] {wards}: {hazard}को {severity} जोखिम। {action} DHM/स्थानीय निकायको निर्देशन मान्नुहोस्।",
}
# Nepali is Unicode (67 per part), so its prefix is kept short to stay within 2 parts.
DEMO_PREFIX = {"en": "DEMO, NOT REAL: ", "ne": "DEMO: "}
WARD_COUNT = {"en": "{n} wards", "ne": "{n} वडा"}


def build_alert_sms(alert, language, wards=None):
    """The SMS for one recipient. Always the same short shape, never the long alert message,
    so it fits in 1-2 parts. If the ward names make it longer than 2 parts, "3 wards" is used
    instead of the names. wards: the alert's wards (passed in to avoid a query per recipient)."""
    language = "ne" if language == "ne" else "en"
    wards = list(alert.wards.all()) if wards is None else wards
    values = {
        "demo": DEMO_PREFIX[language] if alert.source_type == Alert.SourceType.SIMULATED else "",
        "severity": SEVERITY_WORDS[language][alert.severity],
        "hazard": HAZARD_WORDS[language].get(alert.hazard, HAZARD_WORDS[language]["OTHER"]),
        "action": ACTIONS[language].get(alert.hazard, ACTIONS[language]["OTHER"]),
        "wards": ", ".join(w.name_ne if language == "ne" else w.name_en for w in wards),
    }
    text = TEMPLATES[language].format(**values)
    if sms_size(text).parts > MAX_PARTS and len(wards) > 1:
        text = TEMPLATES[language].format(**{**values, "wards": WARD_COUNT[language].format(n=len(wards))})
    return text


# --- 3. Providers ---


class SmsNotConfigured(Exception):
    """The chosen provider is missing settings. The message says what to fix."""


@dataclass
class SendResult:
    ok: bool
    provider_ref: str = ""
    error: str = ""
    temporary: bool = False  # True = worth trying again later (network, provider busy)


def mask(phone):
    """9800000201 -> 98******01, so full numbers do not end up in log files."""
    return phone[:2] + "*" * (len(phone) - 4) + phone[-2:] if len(phone) > 4 else "****"


class ConsoleProvider:
    """Development and demos: sends NOTHING. The text is written to the worker log and the
    delivery is marked SENT with a reference "console:<id>", so the whole chain can be shown
    without a paid account and without any real phone receiving a message."""

    name = "console"

    def send(self, phone, text):
        ref = f"console:{uuid.uuid4().hex[:12]}"
        size = sms_size(text)
        logger.info("SMS NOT SENT (console provider) %s to %s, %d part(s) %s: %s", ref, mask(phone), size.parts, size.encoding, text)
        return SendResult(ok=True, provider_ref=ref)


# Sparrow SMS error codes (docs.sparrowsms.com, API v2) that are about this one number.
# All other 403 codes are about our account (token, sender, credits, IP): also not worth a
# retry, but the message says to fix the settings.
SPARROW_RECEIVER_ERRORS = {1007: "Invalid receiver", 1011: "No valid receiver"}
SPARROW_ACCOUNT_ERRORS = {
    1000: "A required field is missing", 1001: "Invalid IP address (the server's IP may need to be allowed)",
    1002: "Invalid token", 1003: "Account inactive", 1004: "Account inactive", 1005: "Account expired",
    1006: "Account expired", 1008: "Invalid sender", 1010: "Text cannot be empty",
    1012: "No credits available", 1013: "Insufficient credits",
}


class SparrowProvider:
    """Sparrow SMS (Nepal), API v2: POST {token, from, to, text} to /v2/sms/.

    NOT TESTED WITH A REAL ACCOUNT. Written from the public docs (docs.sparrowsms.com, page
    "Push SMS", last updated March 2020). Their docs do not say how Nepali (Unicode) text is
    handled: check this with a real account before relying on it. Off by default.

    Success: HTTP 200, {"count": 1, "response_code": 200, "response": "1 mesages has been queued..."}
    Error:   HTTP 403, {"response_code": 1002, "response": "Invalid Token"}
    Sparrow returns no message id, so provider_ref only records that it was queued.
    """

    name = "sparrow"
    TIMEOUT_SECONDS = 15

    def __init__(self, token, sender, url):
        if not token or not sender:
            raise SmsNotConfigured(
                "SMS_PROVIDER is sparrow but SPARROW_SMS_TOKEN or SPARROW_SMS_SENDER is not set, so no SMS can be sent."
            )
        self.token, self.sender, self.url = token, sender, url

    def send(self, phone, text):
        if phone in DEMO_NUMBERS:
            # The seeded TEST recipients have made-up numbers that may belong to a real person.
            return SendResult(ok=False, error="Seeded demo number: never sent to a real network.")
        body = urllib.parse.urlencode({"token": self.token, "from": self.sender, "to": phone, "text": text}).encode()
        request = urllib.request.Request(self.url, data=body, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self.TIMEOUT_SECONDS) as response:
                answer = json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as error:
            if error.code >= 500 or error.code == 429:
                return SendResult(ok=False, temporary=True, error=f"Sparrow HTTP {error.code}")
            return self._refused(error)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            return SendResult(ok=False, temporary=True, error=f"Could not reach Sparrow: {error}")
        except ValueError:
            return SendResult(ok=False, temporary=True, error="Sparrow sent an answer that is not JSON")
        if answer.get("response_code") == 200:
            return SendResult(ok=True, provider_ref=f"sparrow:queued count={answer.get('count')}")
        return SendResult(ok=False, error=f"Sparrow answer not understood: {str(answer)[:200]}")

    @staticmethod
    def _refused(error):
        try:
            answer = json.loads(error.read() or b"{}")
        except ValueError:
            answer = {}
        code = answer.get("response_code")
        if code in SPARROW_RECEIVER_ERRORS:
            reason = SPARROW_RECEIVER_ERRORS[code]
        elif code in SPARROW_ACCOUNT_ERRORS:
            reason = f"{SPARROW_ACCOUNT_ERRORS[code]}: check the Sparrow settings"
        else:
            reason = str(answer.get("response", "no details"))[:200]
        return SendResult(ok=False, error=f"Sparrow refused (HTTP {error.code}, code {code}): {reason}")


# The numbers seed_sms_recipients uses for its TEST recipients. Made up; never really sent.
DEMO_NUMBERS = {"9800000201", "9800000202"}


def get_provider():
    """The provider chosen by settings.SMS_PROVIDER. Raises SmsNotConfigured if it cannot work."""
    name = (settings.SMS_PROVIDER or "console").lower()
    if name == "console":
        return ConsoleProvider()
    if name == "sparrow":
        return SparrowProvider(settings.SPARROW_SMS_TOKEN, settings.SPARROW_SMS_SENDER, settings.SPARROW_SMS_URL)
    raise SmsNotConfigured(f'SMS_PROVIDER "{settings.SMS_PROVIDER}" is unknown: use "console" or "sparrow".')
