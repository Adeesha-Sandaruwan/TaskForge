from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from apps.operations.dashboard_views import membership
from apps.workspaces.views import require_manager
from .forms import ReportForm
from .models import ReportSchedule, ReportRun
from .releases import audit
from .reporting import report_snapshot
from .scheduling import next_slot


@login_required
@never_cache
def reports(request):
    member=membership(request); ws=member.workspace
    form=ReportForm()
    if request.method=="POST":
        require_manager(member)
        if request.POST.get("action")=="toggle":
            rule=get_object_or_404(ReportSchedule,pk=request.POST.get("schedule"),workspace=ws)
            if rule.owner_id != request.user.pk:
                messages.error(request,"Only the report owner can change its schedule.")
                return redirect("control_reports")
            rule.enabled=not rule.enabled
            if rule.enabled: rule.next_run=next_slot(rule,timezone.now())
            rule.save()
        else:
            form=ReportForm(request.POST)
            if form.is_valid():
                rule=form.save(commit=False);rule.workspace=ws;rule.owner=request.user
                rule.enabled=True;rule.next_run=next_slot(rule,timezone.now());rule.save()
                audit(ws,request.user,"report.scheduled",rule.name)
                return redirect("control_reports")
    return render(request,"control/reports.html",{"current":member,"form":form,
        "rules":ReportSchedule.objects.filter(workspace=ws).order_by("name"),
        "runs":ReportRun.objects.filter(schedule__workspace=ws).select_related("schedule")[:30],
        "preview":report_snapshot(ws)})


@login_required
@never_cache
def report_detail(request,pk):
    member=membership(request)
    run=get_object_or_404(ReportRun,pk=pk,schedule__workspace=member.workspace)
    return render(request,"control/report_detail.html",{"current":member,"run":run})

