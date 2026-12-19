"""Read-only audit log API for the dashboard (COORDINATOR, AUTHORITY and ADMIN).

    GET /api/audit/?action=alert.&since=2026-12-18T00:00:00%2B05:45&limit=50&offset=0
    GET /api/audit/actions/   -> the action names that occur, for the filter list

Nothing here can change or delete an entry: the log is a permanent record.
"""
from drf_spectacular.utils import extend_schema
from rest_framework.generics import ListAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsStaffReader

from .models import AuditLog
from .serializers import AuditLogSerializer, AuditQuerySerializer


class AuditPagination(LimitOffsetPagination):
    default_limit = 50
    max_limit = 200


class AuditLogList(ListAPIView):
    """Recent actions, newest first, with optional filters."""

    permission_classes = [IsStaffReader]
    serializer_class = AuditLogSerializer
    pagination_class = AuditPagination

    @extend_schema(parameters=[AuditQuerySerializer])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        query = AuditQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)  # bad filter values -> 400 with the reason
        f = query.validated_data
        entries = AuditLog.objects.select_related("actor")
        if "action" in f:
            entries = entries.filter(action__startswith=f["action"]) if f["action"].endswith(".") else entries.filter(action=f["action"])
        if "actor" in f:
            entries = entries.filter(actor_id=f["actor"])
        if f.get("system"):
            entries = entries.filter(actor__isnull=True)
        if "target_type" in f:
            entries = entries.filter(target_type=f["target_type"])
        if "target_id" in f:
            entries = entries.filter(target_id=f["target_id"])
        if "since" in f:
            entries = entries.filter(created_at__gte=f["since"])
        if "until" in f:
            entries = entries.filter(created_at__lt=f["until"])
        return entries


class AuditActionList(APIView):
    """The distinct action names in the log, e.g. ["alert.approve", "alert.cancel", ...]."""

    permission_classes = [IsStaffReader]

    @extend_schema(responses={200: list[str]})
    def get(self, request):
        actions = AuditLog.objects.order_by("action").values_list("action", flat=True).distinct()
        return Response(list(actions))
