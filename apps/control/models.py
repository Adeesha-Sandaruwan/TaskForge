from django.conf import settings
from django.db import models
from django.utils import timezone


class Environment(models.Model):
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="environments")
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=16, choices=[("development","Development"),("staging","Staging"),("production","Production")])
    enabled = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace","kind"], name="unique_workspace_environment")]
    def __str__(self): return self.name


class Release(models.Model):
    environment = models.ForeignKey(Environment, on_delete=models.CASCADE, related_name="releases")
    workflow = models.ForeignKey("automations.Workflow", on_delete=models.PROTECT, related_name="releases")
    source_version = models.PositiveIntegerField()
    definition = models.JSONField()
    risk = models.CharField(max_length=16)
    summary = models.CharField(max_length=240)
    state = models.CharField(max_length=16, default="pending", choices=[(s,s.title()) for s in ("pending","active","superseded","rejected")])
    proposed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="proposed_releases")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="reviewed_releases")
    review_reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["environment","workflow"], condition=models.Q(state="active"), name="unique_active_env_release")]
        ordering = ["-created_at"]


class Schedule(models.Model):
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="schedules")
    release = models.ForeignKey(Release, on_delete=models.PROTECT, related_name="schedules")
    name = models.CharField(max_length=120)
    frequency = models.CharField(max_length=12, choices=[(x,x.title()) for x in ("daily","weekly","monthly")])
    local_time = models.TimeField()
    weekday = models.PositiveSmallIntegerField(default=0)
    monthday = models.PositiveSmallIntegerField(default=1)
    timezone_name = models.CharField(max_length=64, default="Asia/Colombo")
    payload = models.JSONField(default=dict)
    enabled = models.BooleanField(default=False)
    next_run = models.DateTimeField(null=True, blank=True, db_index=True)
    last_run = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=500, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="approved_schedules")
    approved_hash = models.CharField(max_length=64, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


from .records import ReportSchedule, ReportRun, Incident, KPI, UsageEvent, RetentionPolicy, UsageLimit

