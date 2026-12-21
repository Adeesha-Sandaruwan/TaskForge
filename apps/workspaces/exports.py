import csv
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden
from django.views.decorators.http import require_GET
from .views import active_workspace
from .models import AutomationOpportunity, BusinessProcess

def safe_cell(value):
    text = "" if value is None else str(value)
    if text[:1] in {"=", "+", "-", "@", "\t", "\r"}:
        return "'" + text
    return text

@login_required
@require_GET
def process_export(request):
    member = active_workspace(request)
    if not member: return HttpResponseForbidden()
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response.write("\ufeff")
    response["Content-Disposition"] = 'attachment; filename="taskforge-process-catalog.csv"'
    writer = csv.writer(response)
    writer.writerow(["Process", "Team", "Owner", "Lifecycle", "Risk", "Classification", "Automation", "Weekly volume", "Cycle minutes", "Manual minutes", "Hourly cost", "Error rate", "Exception rate", "Tools", "Inputs", "Outputs", "Handoffs", "Version"])
    for item in BusinessProcess.objects.filter(workspace=member.workspace).select_related("owner").order_by("title"):
        writer.writerow([safe_cell(item.title),safe_cell(item.team),safe_cell(item.owner.email if item.owner else ""),item.get_lifecycle_display(),item.get_risk_display(),item.get_data_classification_display(),item.get_automation_state_display(),item.weekly_volume,item.cycle_minutes,item.manual_minutes,item.hourly_cost,item.error_rate,item.exception_rate,safe_cell(", ".join(item.systems)),safe_cell(", ".join(item.inputs)),safe_cell(", ".join(item.outputs)),safe_cell(", ".join(item.handoffs)),item.current_version])
    return response

@login_required
@require_GET
def opportunity_export(request):
    member = active_workspace(request)
    if not member: return HttpResponseForbidden()
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response.write("\ufeff")
    response["Content-Disposition"] = 'attachment; filename="taskforge-opportunity-assessment.csv"'
    writer = csv.writer(response)
    writer.writerow(["Opportunity", "Process", "State", "Score", "Value score", "Readiness", "Effort", "Risk", "Annual hours estimate", "Annual value estimate", "Implementation cost", "Monthly run cost", "Time to value days", "Human-led", "Actual annual hours", "Actual annual value"])
    for item in AutomationOpportunity.objects.filter(workspace=member.workspace).select_related("process").order_by("-score"):
        writer.writerow([safe_cell(item.title),safe_cell(item.process.title),item.get_state_display(),item.score,item.value_score,item.readiness_score,item.effort_score,item.risk_score,item.estimated_hours_saved_year,item.estimated_annual_value,item.implementation_cost,item.monthly_run_cost,item.time_to_value_days,item.human_led,item.actual_hours_saved_year,item.actual_annual_value])
    return response
