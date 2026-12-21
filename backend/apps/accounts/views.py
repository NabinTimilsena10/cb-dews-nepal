"""API endpoints under /api/auth/. Logout comes ready-made from Simple JWT (see urls.py).

The mobile app's login and refresh are for CITIZEN accounts only. Staff (COORDINATOR,
AUTHORITY, ADMIN) use the web dashboard, whose session lasts at most 8 hours (web_auth.py):
a 30-day phone token with staff rights would be too risky if a phone is lost or stolen.
"""
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import User
from .serializers import LoginResponseSerializer, LoginSerializer, RegisterSerializer, UserSerializer
from .throttles import LoginIPThrottle, LoginPhoneThrottle, RegisterIPThrottle
from .web_auth import SESSION_END_CLAIM


class RegisterView(generics.CreateAPIView):
    """Create a citizen account."""

    serializer_class = RegisterSerializer
    authentication_classes = []  # ignore any old token the app may still send
    permission_classes = [AllowAny]
    throttle_classes = [RegisterIPThrottle]


# The app shows its own Nepali or English text for this code; detail and detail_ne are for
# other clients and for people reading the API answer.
STAFF_USE_DASHBOARD = {
    "code": "staff_use_dashboard",
    "detail": "Staff accounts cannot log in to the app. Please use the authority dashboard. "
              "To report hazards, register a separate citizen account.",
    "detail_ne": "कर्मचारी खाताबाट एपमा लगइन गर्न मिल्दैन। कृपया अधिकारी ड्यासबोर्ड प्रयोग गर्नुहोस्। "
                 "प्रकोपको सूचना दिन छुट्टै नागरिक खाता खोल्नुहोस्।",
}


def refuse_staff():
    # 401 (not 403): for the app the login has ended, so it forgets the tokens.
    raise AuthenticationFailed(STAFF_USE_DASHBOARD)


class CitizenLoginSerializer(LoginSerializer):
    """The app's login. Simple JWT checks the password first and only then calls get_token,
    so a staff role is refused only with the right password (nothing is revealed about an
    account without it), and before any token is made."""

    @classmethod
    def get_token(cls, user):
        if user.role != User.Role.CITIZEN:
            refuse_staff()
        return super().get_token(user)


class CitizenTokenRefreshSerializer(TokenRefreshSerializer):
    """The app's refresh. Refused, BEFORE a new token is made, for:
    - a staff account (e.g. a token from before staff were refused in the app): the token is
      also cancelled, so it stops working at once;
    - a web dashboard token (it would otherwise come back as a 30-day token and escape the
      8-hour web session)."""

    def validate(self, attrs):
        try:
            refresh = RefreshToken(attrs["refresh"])  # expired, cancelled or tampered with -> 401
        except TokenError as error:
            raise InvalidToken(error.args[0]) from error
        if SESSION_END_CLAIM in refresh.payload:
            raise InvalidToken("A dashboard session cannot be refreshed here.")
        user = User.objects.filter(pk=refresh.payload.get(jwt_settings.USER_ID_CLAIM)).first()
        if user is not None and user.role != User.Role.CITIZEN:
            refresh.blacklist()
            refuse_staff()
        return super().validate(attrs)


@extend_schema(responses=LoginResponseSerializer)
class LoginView(TokenObtainPairView):
    """Log in to the app with phone and password (CITIZEN accounts only; staff get 401 with
    code "staff_use_dashboard"). Returns access and refresh tokens and user info."""

    serializer_class = CitizenLoginSerializer
    throttle_classes = [LoginIPThrottle, LoginPhoneThrottle]


class RefreshView(TokenRefreshView):
    """Swap the app's refresh token for new tokens (CITIZEN accounts only)."""

    serializer_class = CitizenTokenRefreshSerializer


class MeView(generics.RetrieveUpdateAPIView):
    """View or update your own profile."""

    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "head", "options"]  # no PUT

    def get_object(self):
        return self.request.user  # always the logged-in user, never someone else
