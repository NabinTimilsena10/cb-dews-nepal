"""Addresses under /api/: devices/register/ and devices/unregister/."""
from django.urls import path

from .views import RegisterDeviceView, UnregisterDeviceView

urlpatterns = [
    path("devices/register/", RegisterDeviceView.as_view(), name="device-register"),
    path("devices/unregister/", UnregisterDeviceView.as_view(), name="device-unregister"),
]
