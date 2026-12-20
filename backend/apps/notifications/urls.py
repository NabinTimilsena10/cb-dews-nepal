"""Addresses under /api/: devices/register/, devices/unregister/, devices/unlink/ and sms-recipients/."""
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import RegisterDeviceView, SmsRecipientViewSet, UnlinkDeviceView, UnregisterDeviceView

router = DefaultRouter()
router.include_root_view = False
router.register("sms-recipients", SmsRecipientViewSet, basename="sms-recipient")

urlpatterns = [
    path("devices/register/", RegisterDeviceView.as_view(), name="device-register"),
    path("devices/unregister/", UnregisterDeviceView.as_view(), name="device-unregister"),
    path("devices/unlink/", UnlinkDeviceView.as_view(), name="device-unlink"),
] + router.urls
