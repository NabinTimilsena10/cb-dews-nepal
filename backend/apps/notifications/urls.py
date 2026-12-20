"""Addresses under /api/: devices/register/, devices/unregister/ and devices/unlink/."""
from django.urls import path

from .views import RegisterDeviceView, UnlinkDeviceView, UnregisterDeviceView

urlpatterns = [
    path("devices/register/", RegisterDeviceView.as_view(), name="device-register"),
    path("devices/unregister/", UnregisterDeviceView.as_view(), name="device-unregister"),
    path("devices/unlink/", UnlinkDeviceView.as_view(), name="device-unlink"),
]
