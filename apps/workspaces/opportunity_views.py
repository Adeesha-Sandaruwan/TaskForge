from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .assessment import assess
from .models import AuditEvent, AutomationOpportunity, BusinessProcess
from .views import active_workspace

@login_required
def opportunity_list(request):
    member = active_workspace(request)
    if not member: raise PermissionDenied
    qs = AutomationOpportunity.objects.filter(workspace=member.workspace).select_related("process")
    if request.GET.get("state"): qs = qs.filter(state=request.GET["state"])
    if request.GET.get("risk"): qs = qs.filter(process__risk=request.GET["risk"])
    return render(request, "workspaces/opportunity_list.html", {"opportunities": qs, "states": AutomationOpportunity.State.choices, "risks": BusinessProcess.Risk.choices, "filters": request.GET, "current": member})

def refresh_assessment(process, user, workspace):
    estimate = assess(process)
    title = "Automate: " + process.title
    opportunity, _ = AutomationOpportunity.objects.get_or_create(process=process, title=title, defaults={"workspace":workspace,"created_by":user})
    was_edited = opportunity.state == AutomationOpportunity.State.EDITED
    prior_share = opportunity.automation_share_percent
    opportunity.summary = "Deterministic planning estimate from documented process volume, manual work, readiness, and risk. Review assumptions and validate with a pilot."
    opportunity.human_led = opportunity.human_led or process.risk == "high" or process.data_classification in {"confidential", "restricted"}
    share = prior_share if was_edited else estimate["share"]
    opportunity.automation_share_percent = share
    annual_manual_hours = Decimal(process.weekly_volume * process.manual_minutes * 52) / Decimal(60)
    opportunity.estimated_hours_saved_year = (annual_manual_hours * Decimal(share) / Decimal(100)).quantize(Decimal("0.1"))
    opportunity.estimated_annual_value = (opportunity.estimated_hours_saved_year * process.hourly_cost).quantize(Decimal("0.01"))
    if not was_edited:
        opportunity.implementation_cost = estimate["implementation_cost"]
        opportunity.monthly_run_cost = estimate["monthly_run_cost"]
        opportunity.time_to_value_days = estimate["time_to_value_days"]
    opportunity.readiness_score = estimate["readiness"]
    opportunity.effort_score = estimate["effort"]
    opportunity.risk_score = estimate["risk"]
    opportunity.value_score = estimate["value_score"]
    opportunity.score = estimate["score"]
    opportunity.assumptions = {**estimate["assumptions"], "automatable_share": share, "manual_override_preserved": was_edited}
    opportunity.prerequisites = estimate["prerequisites"]
    if opportunity.state == AutomationOpportunity.State.DISMISSED:
        opportunity.state = AutomationOpportunity.State.SUGGESTED
    opportunity.save()
    return opportunity

@login_required
@require_POST
def assess_process(request, process_id):
    member = active_workspace(request)
    if not member or member.role == "viewer": raise PermissionDenied
    process = get_object_or_404(BusinessProcess, workspace=member.workspace, pk=process_id)
    opportunity = refresh_assessment(process, request.user, member.workspace)
    AuditEvent.objects.create(workspace=member.workspace, actor=request.user, action="opportunity.assessed", target=opportunity.title, details={"score":opportunity.score})
    return redirect("opportunity_detail", opportunity_id=opportunity.pk)

@login_required
@require_POST
def assess_workspace(request):
    member = active_workspace(request)
    if not member or member.role == "viewer": raise PermissionDenied
    processes = BusinessProcess.objects.filter(workspace=member.workspace, lifecycle__in=["draft", "active"]).order_by("pk")[:500]
    count = 0
    for process in processes:
        refresh_assessment(process, request.user, member.workspace)
        count += 1
    AuditEvent.objects.create(workspace=member.workspace, actor=request.user, action="opportunity.workspace_assessed", details={"process_count":count})
    messages.success(request, f"Reviewed {count} process records for automation opportunities.")
    return redirect("opportunity_list")

@login_required
def opportunity_detail(request, opportunity_id):
    member = active_workspace(request)
    if not member: raise PermissionDenied
    opportunity = get_object_or_404(AutomationOpportunity.objects.select_related("process"), workspace=member.workspace, pk=opportunity_id)
    return render(request, "workspaces/opportunity_detail.html", {"opportunity":opportunity,"current":member})

@login_required
@require_POST
def opportunity_action(request, opportunity_id):
    member = active_workspace(request)
    if not member or member.role == "viewer": raise PermissionDenied
    item = get_object_or_404(AutomationOpportunity, workspace=member.workspace, pk=opportunity_id)
    action = request.POST.get("action")
    states = {"accept":"accepted","dismiss":"dismissed","revisit":"suggested","planned":"planned","live":"live"}
    if action in states:
        item.state = states[action]
    elif action == "human":
        item.human_led = True
    elif action == "edit":
        try:
            item.implementation_cost = Decimal(request.POST.get("implementation_cost", "0"))
            item.monthly_run_cost = Decimal(request.POST.get("monthly_run_cost", "0"))
            share = int(request.POST.get("automation_share_percent", item.automation_share_percent))
            item.time_to_value_days = int(request.POST.get("time_to_value_days", "30"))
            if min(item.implementation_cost,item.monthly_run_cost)<0 or not 0<=share<=100 or not 1<=item.time_to_value_days<=3650: raise ValueError
            annual_manual_hours = Decimal(item.process.weekly_volume * item.process.manual_minutes * 52) / Decimal(60)
            item.automation_share_percent = share
            item.estimated_hours_saved_year = (annual_manual_hours * Decimal(share) / Decimal(100)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            item.estimated_annual_value = (item.estimated_hours_saved_year * item.process.hourly_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            item.assumptions = {**item.assumptions, "automatable_share": share, "implementation_cost": str(item.implementation_cost), "monthly_run_cost": str(item.monthly_run_cost), "time_to_value_days": item.time_to_value_days}
            item.state = "edited"
        except (ValueError, InvalidOperation):
            messages.error(request,"Enter valid non-negative costs, a 0–100 share, and 1–3650 days.")
            return redirect("opportunity_detail",opportunity_id=item.pk)
    elif action == "measure":
        try:
            item.actual_hours_saved_year = Decimal(request.POST.get("actual_hours_saved_year", ""))
            item.actual_annual_value = Decimal(request.POST.get("actual_annual_value", ""))
            if min(item.actual_hours_saved_year,item.actual_annual_value)<0: raise ValueError
            item.measured_on = timezone.localdate(); item.state = "live"
        except (ValueError,InvalidOperation):
            messages.error(request,"Enter non-negative measured hours and annual value.")
            return redirect("opportunity_detail",opportunity_id=item.pk)
    else:
        from django.http import HttpResponseBadRequest
        return HttpResponseBadRequest("Unknown action")
    item.save()
    AuditEvent.objects.create(workspace=member.workspace,actor=request.user,action="opportunity."+action,target=item.title)
    return redirect("opportunity_detail",opportunity_id=item.pk)

@login_required
def opportunity_compare(request):
    member = active_workspace(request)
    if not member: raise PermissionDenied
    ids = request.GET.getlist("id")[:4]
    items = AutomationOpportunity.objects.filter(workspace=member.workspace,pk__in=ids).select_related("process")
    return render(request,"workspaces/opportunity_compare.html",{"opportunities":items,"current":member})
