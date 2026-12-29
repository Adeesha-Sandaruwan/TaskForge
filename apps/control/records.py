from django.conf import settings
from django.db import models
from django.utils import timezone


class ReportSchedule(models.Model):
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    name = models.CharField(max_length=120)
    frequency = models.CharField(max_length=12, choices=[("weekly","Weekly"),("monthly","Monthly")])
    timezone_name = models.CharField(max_length=64, default="Asia/Colombo")
    local_time = models.TimeField()
    weekday = models.PositiveSmallIntegerField(default=0)
    monthday = models.PositiveSmallIntegerField(default=1)
    enabled = models.BooleanField(default=False)
    next_run = models.DateTimeField(null=True, blank=True, db_index=True)
    last_error = models.CharField(max_length=500, blank=True)


class ReportRun(models.Model):
    schedule = models.ForeignKey(ReportSchedule, on_delete=models.CASCADE, related_name="runs")
    scheduled_for = models.DateTimeField()
    snapshot = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["schedule","scheduled_for"], name="unique_report_occurrence")]
        ordering = ["-created_at"]


class Incident(models.Model):
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE)
    job = models.OneToOneField("automations.ExecutionJob", null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=180)
    severity = models.CharField(max_length=12, choices=[(x,x.title()) for x in ("low","medium","high","critical")], default="medium")
    state = models.CharField(max_length=16, choices=[(x,x.title()) for x in ("open","investigating","resolved")], default="open")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    details = models.TextField(blank=True)
    resolution = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)


class KPI(models.Model):
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE)
    name = models.CharField(max_length=120)
    department = models.CharField(max_length=120, blank=True)
    unit = models.CharField(max_length=30)
    target = models.DecimalField(max_digits=16, decimal_places=2)
    actual = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    period_end = models.DateField()
    updated_at = models.DateTimeField(auto_now=True)


class UsageEvent(models.Model):
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE)
    kind = models.CharField(max_length=16, choices=[(x,x.title()) for x in ("ai","workflow","connector")])
    event_key = models.CharField(max_length=160)
    units = models.PositiveBigIntegerField(default=1)
    cost = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace","event_key"], name="unique_usage_event")]
        indexes = [models.Index(fields=["workspace","kind","created_at"], name="control_usage_period")]


class RetentionPolicy(models.Model):
    workspace = models.OneToOneField("workspaces.Workspace", on_delete=models.CASCADE)
    notification_days = models.PositiveSmallIntegerField(default=90)
    report_days = models.PositiveSmallIntegerField(default=365)
    enabled = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)


class UsageLimit(models.Model):
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE)
    kind = models.CharField(max_length=16, choices=[(x,x.title()) for x in ("ai","workflow","connector")])
    monthly_limit = models.PositiveBigIntegerField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace","kind"], name="unique_usage_limit")]

