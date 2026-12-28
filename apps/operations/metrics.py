from datetime import timedelta
from decimal import Decimal
from django.db.models import Count, Sum
from django.utils import timezone
from apps.automations.models import Approval, Connector, ExecutionJob, Workflow
from apps.workspaces.models import AutomationOpportunity


def dashboard_metrics(workspace, days=30):
    since = timezone.now() - timedelta(days=days)
    jobs = ExecutionJob.objects.filter(workspace=workspace, created_at__gte=since)
    counts = {row["state"]: row["count"] for row in jobs.values("state").annotate(count=Count("id"))}
    total = sum(counts.values())
    finished = counts.get("succeeded", 0) + counts.get("failed", 0)
    return {
        "jobs": total, "failed": counts.get("failed", 0),
        "running": counts.get("running", 0), "queued": counts.get("queued", 0) + counts.get("retrying", 0),
        "success_rate": round(100 * counts.get("succeeded", 0) / finished) if finished else None,
        "pending": Approval.objects.filter(workspace=workspace, state="pending").count(),
        "connected": Connector.objects.filter(workspace=workspace, status="connected", emergency_stopped=False).count(),
        "published": Workflow.objects.filter(workspace=workspace, state="published", emergency_stopped=False).count(),
        "stopped": workspace.automation_emergency_stopped,
    }


def business_analytics(workspace):
    rows = AutomationOpportunity.objects.filter(workspace=workspace)
    totals = rows.aggregate(
        estimated_hours=Sum("estimated_hours_saved_year"), estimated_value=Sum("estimated_annual_value"),
        implementation=Sum("implementation_cost"), monthly=Sum("monthly_run_cost"),
        measured_hours=Sum("actual_hours_saved_year"), measured_value=Sum("actual_annual_value"),
        measured_count=Count("id", filter=__import__("django.db.models", fromlist=["Q"]).Q(measured_on__isnull=False)),
    )
    for key in ("estimated_hours", "estimated_value", "implementation", "monthly", "measured_hours", "measured_value"):
        totals[key] = totals[key] or Decimal(0)
    totals["annual_cost"] = totals["implementation"] + totals["monthly"] * 12
    totals["estimated_net"] = totals["estimated_value"] - totals["annual_cost"]
    totals["roi"] = round(totals["estimated_net"] / totals["annual_cost"] * 100, 1) if totals["annual_cost"] else None
    measured = rows.filter(measured_on__isnull=False).aggregate(value=Sum("estimated_annual_value"))
    totals["measured_estimate"] = measured["value"] or Decimal(0)
    scale = max(totals["measured_estimate"], totals["measured_value"], Decimal(1))
    totals["estimate_bar"] = round(totals["measured_estimate"] / scale * 100)
    totals["actual_bar"] = round(totals["measured_value"] / scale * 100)
    return totals

