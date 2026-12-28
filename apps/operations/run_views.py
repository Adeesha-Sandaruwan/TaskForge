from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from apps.automations.models import ExecutionJob
from apps.workspaces.views import require_manager
from .dashboard_views import membership
from .monitoring import explain_error, job_timeline, retry_block_reason, retry_job


def run_data(job):
    return {"state": job.state, "attempts": job.attempts, "max_attempts": job.max_attempts,
            "error": explain_error(job.error) if job.error else "", "steps": job_timeline(job)}


@login_required
@never_cache
def runs(request):
    member = membership(request)
    qs = ExecutionJob.objects.filter(workspace=member.workspace).select_related("workflow").order_by("-created_at")
    state = request.GET.get("state", "")
    if state in dict(ExecutionJob.STATES): qs = qs.filter(state=state)
    return render(request, "operations/runs.html", {"current": member, "page": Paginator(qs, 25).get_page(request.GET.get("page")),
                  "states": ExecutionJob.STATES, "state": state})


@login_required
@never_cache
def run_detail(request, pk):
    member = membership(request)
    job = get_object_or_404(ExecutionJob.objects.select_related("workflow", "workspace"), pk=pk, workspace=member.workspace)
    data = run_data(job)
    if request.GET.get("status") == "1": return JsonResponse(data)
    return render(request, "operations/run_detail.html", {"current": member, "job": job, "data": data,
                  "retry_reason": retry_block_reason(job)})


@login_required
@require_POST
def retry(request, pk):
    member = membership(request)
    require_manager(member)
    job = get_object_or_404(ExecutionJob, pk=pk, workspace=member.workspace)
    try:
        retry_job(job)
        messages.success(request, "Run queued for retry.")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("ops_run_detail", pk=pk)

