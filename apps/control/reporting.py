from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from apps.operations.metrics import business_analytics, dashboard_metrics
from apps.operations.notifications import notify
from apps.workspaces.models import Membership
from .models import ReportSchedule, ReportRun
from .scheduling import next_slot


def report_snapshot(workspace):
    value = business_analytics(workspace)
    health = dashboard_metrics(workspace, 30)
    return {"period": "Last 30 days for runs; annual estimates for value",
            "currency": workspace.currency_code, "health": health,
            "value": {key:str(value[key]) if value[key] is not None else None for key in
                      ("estimated_value","measured_value","estimated_hours","measured_hours","annual_cost","roi")}}


def run_due_reports():
    now = timezone.now()
    ids = list(ReportSchedule.objects.filter(enabled=True, next_run__lte=now).values_list("pk",flat=True))
    for pk in ids:
        with transaction.atomic():
            rule = ReportSchedule.objects.select_for_update().select_related("workspace","owner").filter(pk=pk,enabled=True,next_run__lte=now).first()
            if not rule: continue
            if not Membership.objects.filter(workspace=rule.workspace,user=rule.owner,role__in=["owner","admin"]).exists():
                rule.enabled=False; rule.last_error="Report owner no longer has management access."
                rule.save(); continue
            run, _ = ReportRun.objects.get_or_create(schedule=rule, scheduled_for=rule.next_run,
                                                       defaults={"snapshot":report_snapshot(rule.workspace)})
            notify(rule.workspace, [rule.owner_id], "report", f"report:{run.pk}", "Business report ready",
                   f"{rule.name} is ready to review.", reverse("control_report_detail",args=[run.pk]))
            rule.next_run=next_slot(rule,now); rule.last_error=""; rule.save()

