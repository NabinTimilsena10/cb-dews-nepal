"""Audit log entries as JSON, for the dashboard (read only)."""
from rest_framework import serializers

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    # Name and role only: the dashboard does not need the actor's phone number.
    actor_name = serializers.CharField(source="actor.full_name", default=None, read_only=True)
    actor_role = serializers.CharField(source="actor.role", default=None, read_only=True)

    class Meta:
        model = AuditLog
        fields = ["id", "created_at", "action", "actor", "actor_name", "actor_role", "target_type", "target_id", "details"]
        read_only_fields = fields


class AuditQuerySerializer(serializers.Serializer):
    """Checks the optional filters of /api/audit/."""

    action = serializers.CharField(required=False, help_text='Exact action, e.g. "alert.publish", or a prefix ending in "." such as "alert."')
    actor = serializers.IntegerField(required=False, min_value=1, help_text="User id")
    system = serializers.BooleanField(required=False, help_text="true = only actions done by the system (no actor)")
    target_type = serializers.CharField(required=False, help_text='e.g. "alerts.Alert"')
    target_id = serializers.CharField(required=False)
    since = serializers.DateTimeField(required=False)
    until = serializers.DateTimeField(required=False)
