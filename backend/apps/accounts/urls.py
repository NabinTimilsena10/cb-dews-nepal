"""Addresses under /api/auth/. The mobile app uses login/, refresh/ and logout/ (tokens in the
JSON body; CITIZEN accounts only); the web dashboard uses web/... (refresh token in an httpOnly cookie, see web_auth.py)."""
from django.urls import path
from rest_framework_simplejwt.views import TokenBlacklistView

from .views import LoginView, MeView, RefreshView, RegisterView
from .web_auth import WebCsrfView, WebLoginView, WebLogoutView, WebRefreshView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("logout/", TokenBlacklistView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("web/csrf/", WebCsrfView.as_view(), name="auth-web-csrf"),
    path("web/login/", WebLoginView.as_view(), name="auth-web-login"),
    path("web/refresh/", WebRefreshView.as_view(), name="auth-web-refresh"),
    path("web/logout/", WebLogoutView.as_view(), name="auth-web-logout"),
]
