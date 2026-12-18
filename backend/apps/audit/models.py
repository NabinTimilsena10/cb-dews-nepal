"""A permanent record of important actions: who did what, to which record, and when."""
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class AuditLog(models.Model):
    # SET_NULL: if a user is ever deleted, their log entries stay (with no actor).
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("actor"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        help_text=_("Empty when the system did it, e.g. a command or scheduled job."),
    )
    action = models.CharField(_("action"), max_length=50, help_text=_('For example "alert.approve".'))
    # Which record the action was about, e.g. target_type "alerts.Alert", target_id "7".
    # Plain text instead of a foreign key, so one table can point at any model.
    target_type = models.CharField(_("target type"), max_length=100, blank=True)
    target_id = models.CharField(_("target id"), max_length=64, blank=True)
    details = models.JSONField(_("details"), default=dict, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["target_type", "target_id"])]

    def __str__(self):
        who = self.actor or "system"
        return f"{self.created_at:%Y-%m-%d %H:%M} {who}: {self.action} {self.target_type} #{self.target_id}"


def log_action(actor, action, target=None, details=None):
    """Write one audit entry. Call it from any app, for example:

        log_action(request.user, "alert.approve", alert, {"from": "DRAFT", "to": "APPROVED"})

    actor may be None (or a visitor who is not logged in) for actions done by the system.
    """
    if actor is not None and not actor.is_authenticated:
        actor = None
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target._meta.label if target is not None else "",
        target_id=str(target.pk) if target is not None else "",
        details=details or {},
    )
