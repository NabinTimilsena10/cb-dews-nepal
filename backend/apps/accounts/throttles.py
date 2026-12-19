"""Rate limits for register and login. The limits are in settings (DEFAULT_THROTTLE_RATES)."""
import hashlib

from rest_framework.throttling import SimpleRateThrottle

from .fields import normalise_phone


class IPThrottle(SimpleRateThrottle):
    """Counts requests from one internet (IP) address."""

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class RegisterIPThrottle(IPThrottle):
    scope = "register_ip"


class LoginIPThrottle(IPThrottle):
    scope = "login_ip"


class WebRefreshIPThrottle(IPThrottle):
    """The web dashboard refreshes its access token every 15 minutes per open tab."""

    scope = "web_refresh_ip"


class LoginPhoneThrottle(SimpleRateThrottle):
    """Counts login attempts on one phone number, even if they come from many addresses."""

    scope = "login_phone"

    def get_cache_key(self, request, view):
        phone = request.data.get("phone") if hasattr(request.data, "get") else None
        if not phone:
            return None  # nothing to count; the login itself will be rejected
        # Hashed so phone numbers are not kept in the cache as plain text.
        ident = hashlib.sha256(normalise_phone(str(phone)).encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}
