"""API endpoints under /api/auth/. Refresh and logout come ready-made from Simple JWT (see urls.py)."""
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.views import TokenObtainPairView

from .serializers import LoginResponseSerializer, LoginSerializer, RegisterSerializer, UserSerializer
from .throttles import LoginIPThrottle, LoginPhoneThrottle, RegisterIPThrottle


class RegisterView(generics.CreateAPIView):
    """Create a citizen account."""

    serializer_class = RegisterSerializer
    authentication_classes = []  # ignore any old token the app may still send
    permission_classes = [AllowAny]
    throttle_classes = [RegisterIPThrottle]


@extend_schema(responses=LoginResponseSerializer)
class LoginView(TokenObtainPairView):
    """Log in with phone and password. Returns access and refresh tokens and user info."""

    serializer_class = LoginSerializer
    throttle_classes = [LoginIPThrottle, LoginPhoneThrottle]


class MeView(generics.RetrieveUpdateAPIView):
    """View or update your own profile."""

    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "head", "options"]  # no PUT

    def get_object(self):
        return self.request.user  # always the logged-in user, never someone else
