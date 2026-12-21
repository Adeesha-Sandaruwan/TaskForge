import json
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from .models import AuditEvent, BusinessProcess, ProcessDocument, ProcessVersion
from .process_forms import BusinessProcessForm, ProcessDocumentForm
from .process_insights import discover_insights
from .views import active_workspace

def editable(membership):
    if not membership or membership.role == "viewer":
        raise PermissionDenied

def process_snapshot(process):
    data = {}
    for field in ("title", "purpose", "team", "lifecycle", "risk", "data_classification", "automation_state", "systems", "inputs", "outputs", "handoffs", "steps", "diagram_source", "policy_references", "data_notes", "weekly_volume", "cycle_minutes", "manual_minutes", "error_rate", "exception_rate", "approval_wait_minutes", "manual_entry_percent"):
        data[field] = getattr(process, field)
    data["owner_id"] = process.owner_id
    data["hourly_cost"] = str(process.hourly_cost)
    data["error_rate"] = str(process.error_rate)
    data["exception_rate"] = str(process.exception_rate)
    return data

@login_required
def process_list(request):
    member = active_workspace(request)
    if not member: raise PermissionDenied
    qs = BusinessProcess.objects.filter(workspace=member.workspace).select_related("owner", "updated_by")
    query = request.GET.get("q", "").strip()
    if query:
        from django.db.models import Q
        qs = qs.filter(Q(title__icontains=query) | Q(team__icontains=query) | Q(purpose__icontains=query))
    for field in ("team", "risk", "lifecycle", "automation_state"):
        value = request.GET.get(field, "").strip()
        if value: qs = qs.filter(**{field: value})
    value_band = request.GET.get("value", "")
    if value_band:
        from django.db.models import DecimalField, ExpressionWrapper, F
        gross = ExpressionWrapper(F("weekly_volume") * F("manual_minutes") * F("hourly_cost") * 52 / 60, output_field=DecimalField(max_digits=18, decimal_places=2))
        qs = qs.annotate(annual_manual_value=gross)
        if value_band == "high": qs = qs.filter(annual_manual_value__gte=10000)
        elif value_band == "medium": qs = qs.filter(annual_manual_value__gte=1000, annual_manual_value__lt=10000)
        elif value_band == "low": qs = qs.filter(annual_manual_value__lt=1000)
    teams = BusinessProcess.objects.filter(workspace=member.workspace).exclude(team="").values_list("team", flat=True).distinct()
    return render(request, "workspaces/process_list.html", {"processes": qs.order_by("title"), "teams": teams, "risks": BusinessProcess.Risk.choices, "lifecycles": BusinessProcess.Lifecycle.choices, "automation_states": BusinessProcess.AutomationState.choices, "filters": request.GET, "current": member})

@login_required
@require_http_methods(["GET", "POST"])
def process_edit(request, process_id=None):
    member = active_workspace(request)
    editable(member)
    process = get_object_or_404(BusinessProcess, workspace=member.workspace, pk=process_id) if process_id else None
    form = BusinessProcessForm(request.POST or None, instance=process, workspace=member.workspace)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            process = form.save(commit=False)
            process.workspace = member.workspace
            process.updated_by = request.user
            if not process.pk: process.created_by = request.user
            process.current_version += 1
            process.save()
            form.save_m2m()
            ProcessVersion.objects.create(process=process, version=process.current_version, editor=request.user, snapshot=process_snapshot(process), change_note=request.POST.get("change_note", "Updated process documentation")[:240])
            AuditEvent.objects.create(workspace=member.workspace, actor=request.user, action="process.saved", target=process.title, details={"version": process.current_version})
        messages.success(request, "Process saved as version %s." % process.current_version)
        return redirect("process_detail", process_id=process.pk)
    return render(request, "workspaces/process_form.html", {"form": form, "process": process, "current": member, "creating": process is None})

@login_required
def process_detail(request, process_id):
    member = active_workspace(request)
    if not member: raise PermissionDenied
    process = get_object_or_404(BusinessProcess.objects.select_related("owner", "updated_by", "created_by"), workspace=member.workspace, pk=process_id)
    return render(request, "workspaces/process_detail.html", {"process": process, "current": member, "versions": process.versions.select_related("editor")[:12], "documents": process.documents.select_related("uploaded_by"), "opportunities": process.opportunities.all(), "insights": discover_insights(process, BusinessProcess.objects.filter(workspace=member.workspace).only("id", "title", "team", "systems", "inputs"))})

@login_required
@require_http_methods(["POST"])
def process_restore(request, process_id, version_id):
    member = active_workspace(request); editable(member)
    process = get_object_or_404(BusinessProcess, workspace=member.workspace, pk=process_id)
    version = get_object_or_404(ProcessVersion, process=process, pk=version_id)
    for field, value in version.snapshot.items(): setattr(process, field, value)
    process.updated_by = request.user; process.current_version += 1; process.save()
    ProcessVersion.objects.create(process=process, version=process.current_version, editor=request.user, snapshot=process_snapshot(process), change_note="Restored revision %s" % version.version)
    AuditEvent.objects.create(workspace=member.workspace, actor=request.user, action="process.version_restored", target=process.title)
    return redirect("process_detail", process_id=process.pk)

@login_required
@require_http_methods(["GET", "POST"])
def process_document_add(request, process_id):
    member = active_workspace(request); editable(member)
    process = get_object_or_404(BusinessProcess, workspace=member.workspace, pk=process_id)
    form = ProcessDocumentForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        document = form.save(commit=False); document.process=process; document.uploaded_by=request.user
        uploaded = form.cleaned_data.get("attachment"); document.source_filename = uploaded.name[:255] if uploaded else ""
        document.save()
        AuditEvent.objects.create(workspace=member.workspace, actor=request.user, action="process.document_added", target=process.title)
        return redirect("process_detail", process_id=process.pk)
    return render(request, "workspaces/process_document_form.html", {"form": form, "process": process, "current": member})
