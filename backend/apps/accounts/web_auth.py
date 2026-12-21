"""Login for the web dashboard (browser), under /api/auth/web/.

The mobile app keeps using /api/auth/login/, refresh/ and logout/, which return both tokens
in the JSON body. A browser is different: anything JavaScript can read, a malicious script
injected into the page (XSS) could also read. So for the web:

- the short-lived ACCESS token (15 min) is returned in the body; the React app keeps it in
  memory only (never in localStorage) and sends it in the Authorization header;
- the REFRESH token is put in a cookie that JavaScript cannot read (httpOnly), that is sent
  only to /api/auth/web/ (path), never with requests started by other websites' links or
  forms except plain navigation (SameSite=Lax), and only over HTTPS in production (Secure).

A web (staff) session is short, unlike the mobile app's 30 days:
- it ends at most WEB_SESSION_LIFETIME (8 hours, a working day) after the login. The end
  time is written into the refresh token (claim "web_session_end", signed, so it cannot be
  changed), and no token made from it, refreshed or access, can expire later. Refreshing
  does not start a new 8 hours;
- the cookie has no expiry date (a browser-session cookie), so closing the browser ends it.

Because the browser sends that cookie automatically, another website could try to make the
browser call these endpoints (cross-site request forgery, CSRF). So every POST here must
also carry a CSRF token in the X-CSRFToken header. The React app gets it from GET csrf/.
Another website cannot read that token, so it cannot send it.

    GET  csrf/      -> {"csrf_token": "..."} and the csrftoken cookie
    POST login/     {"phone", "password"} -> {"access", "user"} + refresh cookie
    POST refresh/   (cookie)              -> {"access", "user"} + a NEW refresh cookie
    POST logout/    (cookie)              -> 204, token blacklisted, cookie removed
"""
from django.conf import settings
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.authentication import CSRFCheck
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import User
from .serializers import LoginSerializer, UserSerializer
from .throttles import LoginIPThrottle, LoginPhoneThrottle, WebRefreshIPThrottle


# --- The web session: at most 8 hours from the login ---

SESSION_END_CLAIM = "web_session_end"


class WebRefreshToken(RefreshToken):
    """A refresh token of a web login. Never valid after its session end (SESSION_END_CLAIM,
    seconds since 1970), however often it is refreshed: Simple JWT's rotation calls set_exp(),
    which is capped here. A token without a session end (a mobile token, or a web cookie from
    before this rule) is refused."""

    def verify(self):
        super().verify()
        if SESSION_END_CLAIM not in self.payload:
            raise TokenError("Not a web session token. Please log in again.")

    def set_exp(self, claim="exp", from_time=None, lifetime=None):
        super().set_exp(claim, from_time, lifetime)
        end = self.payload.get(SESSION_END_CLAIM)
        if claim == "exp" and end is not None:
            self.payload["exp"] = min(self.payload["exp"], end)

    @property
    def access_token(self):
        access = super().access_token  # copies the session end claim too
        access.payload["exp"] = min(access.payload["exp"], self.payload[SESSION_END_CLAIM])
        return access

    @classmethod
    def start_session(cls, token):
        """Turn a fresh login's refresh token (a string) into a web session token."""
        refresh = cls(token, verify=False)
        refresh.payload[SESSION_END_CLAIM] = int((refresh.current_time + settings.WEB_SESSION_LIFETIME).timestamp())
        refresh.set_exp()  # now capped at the session end
        return refresh


class WebLoginSerializer(LoginSerializer):
    """Like the mobile login, but the tokens end with the 8-hour web session."""

    def validate(self, attrs):
        data = super().validate(attrs)
        refresh = WebRefreshToken.start_session(data["refresh"])
        data["refresh"], data["access"] = str(refresh), str(refresh.access_token)
        return data


class WebTokenRefreshSerializer(TokenRefreshSerializer):
    token_class = WebRefreshToken


# --- The refresh cookie ---


def set_refresh_cookie(response, refresh_token):
    # No max_age/expires: a browser-session cookie, removed when the browser is closed.
    # (The token inside ends after at most 8 hours anyway, see WebRefreshToken.)
    response.set_cookie(
        settings.WEB_REFRESH_COOKIE_NAME,
        refresh_token,
        path=settings.WEB_REFRESH_COOKIE_PATH,
        secure=settings.WEB_REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )


def delete_refresh_cookie(response):
    # Same name, path and flags, otherwise the browser keeps the old cookie.
    response.delete_cookie(
        settings.WEB_REFRESH_COOKIE_NAME,
        path=settings.WEB_REFRESH_COOKIE_PATH,
        samesite="Lax",
    )


def refresh_cookie(request):
    return request.COOKIES.get(settings.WEB_REFRESH_COOKIE_NAME, "")


# --- CSRF ---


class CsrfProtectedMixin:
    """Check the CSRF token before anything else, the same way Django does for forms.

    DRF switches Django's CSRF check off for API views (they normally use the Authorization
    header, which other websites cannot set). These views use a cookie, so they switch it
    back on. A missing or wrong token gives 403.
    """

    def initial(self, request, *args, **kwargs):
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            check = CSRFCheck(lambda _request: None)
            check.process_request(request)  # reads the csrftoken cookie
            reason = check.process_view(request, None, (), {})
            if reason:
                raise PermissionDenied(f"CSRF check failed: {reason}")
        super().initial(request, *args, **kwargs)


# --- Views ---

WebSessionSerializer = inline_serializer(
    "WebSession", {"access": serializers.CharField(), "user": UserSerializer()}
)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class WebCsrfView(APIView):
    """Give the browser a CSRF token (also set as the csrftoken cookie)."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses=inline_serializer("CsrfToken", {"csrf_token": serializers.CharField()}))
    def get(self, request):
        return Response({"csrf_token": get_token(request)})


@extend_schema(responses=WebSessionSerializer)
class WebLoginView(CsrfProtectedMixin, TokenObtainPairView):
    """Log in with phone and password. The refresh token goes into an httpOnly cookie."""

    serializer_class = WebLoginSerializer
    throttle_classes = [LoginIPThrottle, LoginPhoneThrottle]

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)  # 401 on a wrong phone or password
        set_refresh_cookie(response, response.data.pop("refresh"))
        return response


@extend_schema(request=None, responses=WebSessionSerializer)
class WebRefreshView(CsrfProtectedMixin, TokenRefreshView):
    """Swap the refresh cookie for a new access token and a new refresh cookie.

    The old refresh token is blacklisted (ROTATE_REFRESH_TOKENS), so a stolen copy of an
    old cookie is useless. On failure the cookie is NOT deleted: when two tabs refresh at
    the same moment, the losing tab's answer would otherwise delete the winner's new cookie.
    An invalid cookie does no harm and is replaced at the next login.
    """

    serializer_class = WebTokenRefreshSerializer
    throttle_classes = [WebRefreshIPThrottle]

    def post(self, request, *args, **kwargs):
        token = refresh_cookie(request)
        if not token:
            raise AuthenticationFailed("Not logged in.", "no_refresh_cookie")
        serializer = self.get_serializer(data={"refresh": token})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as error:  # expired, blacklisted or tampered with
            raise InvalidToken(error.args[0]) from error
        except User.DoesNotExist as error:  # the account was deleted
            raise AuthenticationFailed("No active account found for the given token.") from error
        data = serializer.validated_data
        user_id = RefreshToken(data["refresh"], verify=False)[jwt_settings.USER_ID_CLAIM]
        user = User.objects.get(pk=user_id)
        response = Response({"access": data["access"], "user": UserSerializer(user).data})
        set_refresh_cookie(response, data["refresh"])
        return response


class WebLogoutView(CsrfProtectedMixin, APIView):
    """Blacklist the refresh cookie's token and remove the cookie. Always succeeds."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [WebRefreshIPThrottle]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        token = refresh_cookie(request)
        if token:
            try:
                RefreshToken(token).blacklist()
            except TokenError:
                pass  # already invalid: nothing to cancel
        response = Response(status=status.HTTP_204_NO_CONTENT)
        delete_refresh_cookie(response)
        return response
