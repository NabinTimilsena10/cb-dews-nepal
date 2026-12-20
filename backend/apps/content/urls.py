"""Addresses under /api/: contacts/, guidelines/ and offline-bundle/."""
from django.urls import path

from .views import ContactList, GuidelineList, OfflineBundle

urlpatterns = [
    path("contacts/", ContactList.as_view(), name="contact-list"),
    path("guidelines/", GuidelineList.as_view(), name="guideline-list"),
    path("offline-bundle/", OfflineBundle.as_view(), name="offline-bundle"),
]
