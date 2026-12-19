"""Addresses under /api/audit/."""
from django.urls import path

from .views import AuditActionList, AuditLogList

urlpatterns = [
    path("", AuditLogList.as_view(), name="audit-list"),
    path("actions/", AuditActionList.as_view(), name="audit-actions"),
]
