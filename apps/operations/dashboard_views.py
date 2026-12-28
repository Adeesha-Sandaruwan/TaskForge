from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from apps.workspaces.views import active_workspace
from apps.automations.models import ExecutionJob
from .metrics import dashboard_metrics
from .metrics import business_analytics


def membership(request):
    member = active_workspace(request)
    if not member: raise PermissionDenied
    return member


@login_required
@never_cache
def dashboard(request):
    member = membership(request)
    days = int(request.GET.get("days", 30)) if request.GET.get("days", "30") in ("7", "30", "90") else 30
    context = {"current": member, "days": days, "metrics": dashboard_metrics(member.workspace, days),
               "recent_jobs": ExecutionJob.objects.filter(workspace=member.workspace).select_related("workflow").order_by("-created_at")[:8]}
    context["value"] = business_analytics(member.workspace)
    template = "operations/dashboard_fragment.html" if request.GET.get("fragment") == "1" else "operations/dashboard.html"
    return render(request, template, context)

