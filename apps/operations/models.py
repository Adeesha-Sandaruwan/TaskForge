from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    class Kind(models.TextChoices):
        FAILURE = "failure", "Workflow failure"
        APPROVAL = "approval", "Approval request"
        ESCALATION = "escalation", "Approval escalation"
        EXPIRY = "expiry", "Connection needs attention"
        REPORT = "report", "Business reports"
        INCIDENT = "incident", "Incident updates"
        SECURITY = "security", "Security alerts"

    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    event_key = models.CharField(max_length=160)
    title = models.CharField(max_length=180)
    body = models.CharField(max_length=600)
    path = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    email_state = models.CharField(max_length=16, default="skipped")
    email_attempts = models.PositiveSmallIntegerField(default=0)
    email_due_at = models.DateTimeField(default=timezone.now)
    email_lease_until = models.DateTimeField(null=True, blank=True)
    email_lease_token = models.CharField(max_length=64, blank=True)
    email_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "recipient", "event_key"], name="unique_ops_notification")]
        indexes = [
            models.Index(fields=["workspace", "recipient", "-created_at"], name="ops_recipient_recent"),
            models.Index(fields=["email_state", "email_due_at"], name="ops_email_due"),
        ]


class AlertPreference(models.Model):
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    email_enabled = models.BooleanField(default=False)
    kinds = models.JSONField(default=list)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "user"], name="unique_ops_preferences")]

