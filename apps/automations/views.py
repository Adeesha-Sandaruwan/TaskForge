import json
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from . import governance
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.workspaces.models import AuditEvent, Membership
from apps.workspaces.views import active_workspace, require_manager
from .forms import ConnectorForm, WorkflowForm
from .models import Approval, Connector, ConnectorEvent, Simulation, Workflow, WorkflowVersion
from .policies import required_policy
from .engine import evaluate
from .models import ExecutionJob
from .connector_forms import ConnectionForm
from .providers.catalog import SPECS

def _member(request):
    member=active_workspace(request)
    if not member: raise PermissionDenied
    return member

@login_required
def workflow_list(request):
    m=_member(request); return render(request,"automations/list.html",{"current":m,"workflows":Workflow.objects.filter(workspace=m.workspace)})

@login_required
def workflow_create(request):
    m=_member(request); require_manager(m)
    form=WorkflowForm(request.POST or None,initial={"definition_text":"[]"})
    if request.method=="POST" and form.is_valid():
        w=form.save(commit=False);w.workspace=m.workspace;w.owner=request.user;w.definition={"steps":form.cleaned_data["definition_text"]};w.save();w.current_version=1;w.save(update_fields=["current_version"]);WorkflowVersion.objects.create(workflow=w,number=1,definition=w.definition,editor=request.user,note="Created workflow");AuditEvent.objects.create(workspace=m.workspace,actor=request.user,action="workflow.created",target=w.name);return redirect("workflow_detail",workflow_id=w.pk)
    return render(request,"automations/form.html",{"current":m,"form":form})

@login_required
def workflow_detail(request,workflow_id):
    m=_member(request);w=get_object_or_404(Workflow,pk=workflow_id,workspace=m.workspace);form=WorkflowForm(request.POST or None,instance=w,initial={"definition_text":json.dumps(w.definition.get("steps",[]),indent=2)})
    if request.method=="POST":
        require_manager(m)
        action=request.POST.get("action")
        if action=="save" and form.is_valid():
            w=form.save(commit=False);w.definition={"steps":form.cleaned_data["definition_text"]};w.current_version+=1;w.state=Workflow.State.DRAFT;w.save();WorkflowVersion.objects.create(workflow=w,number=w.current_version,definition=w.definition,editor=request.user,note="Saved draft");AuditEvent.objects.create(workspace=m.workspace,actor=request.user,action="workflow.draft_saved",target=w.name);return redirect("workflow_detail",workflow_id=w.pk)
        if action=="simulate":
            raw=request.POST.get("sample_payload","{}")
            try: sample=json.loads(raw)
            except json.JSONDecodeError: sample={"_invalid_input":raw}
            result=evaluate(w.definition.get("steps",[]),sample,request.POST.get("outcome","success"));Simulation.objects.create(workflow=w,actor=request.user,sample=sample,result=result);return render(request,"automations/detail.html",{"current":m,"workflow":w,"form":form,"simulations":w.simulations.all()[:5],"result":result})
        if action=="publish":
            try: governance.create_request(w,request.user)
            except ValidationError as exc: messages.error(request,exc.messages[0]);return redirect("workflow_detail",workflow_id=w.pk)
            w.state=Workflow.State.PENDING;w.save(update_fields=["state"]);messages.success(request,"Sent for independent approval.");return redirect("workflow_detail",workflow_id=w.pk)
        if action in {"pause","resume","stop"}:
            if action=="resume" and m.workspace.automation_emergency_stopped: raise PermissionDenied
            if action=="stop":
                from .stops import set_stop
                set_stop(m.workspace,request.user,"workflow",w.pk,True,"Workflow emergency stop")
            else:
                w.emergency_stopped=False;w.state=Workflow.State.PAUSED if action=="pause" else Workflow.State.DRAFT;w.save(update_fields=["emergency_stopped","state"])
                governance.event(m.workspace,request.user,"workflow."+action,workflow_id=w.pk)
            return redirect("workflow_detail",workflow_id=w.pk)
    return render(request,"automations/detail.html",{"current":m,"workflow":w,"form":form,"simulations":w.simulations.all()[:5]})

@login_required
def connector_list(request):
    m=_member(request);form=ConnectionForm(request.POST or None)
    if request.method=="POST":
        require_manager(m)
        if form.is_valid():
            data=form.cleaned_data;vendor=data["vendor"];spec=SPECS.get(vendor)
            c=Connector.objects.create(workspace=m.workspace,name=data["name"],created_by=request.user,provider=spec.category if spec else "generic_api",permissions=list(spec.scopes) if spec else [],config={k:v for k,v in data.items() if k in {"vendor","tenant","spreadsheet_id","alias"} and v},status="disconnected")
            ConnectorEvent.objects.create(connector=c,actor=request.user,action="created");return redirect("connector_list")
    return render(request,"automations/connectors.html",{"current":m,"form":form,"connectors":Connector.objects.filter(workspace=m.workspace)})

@login_required
@require_POST
def connector_action(request,connector_id):
    m=_member(request);require_manager(m);c=get_object_or_404(Connector,pk=connector_id,workspace=m.workspace);action=request.POST.get("action")
    if c.emergency_stopped and action=="test": raise PermissionDenied("Release the emergency stop first.")
    if action=="disconnect":
        from .models import ProviderCredential
        from .providers.http import revoke_tokens
        if c.provider!="generic_api":
            try:
                if not revoke_tokens(c): messages.warning(request,"Connection removed locally. Revoke access in the provider account if needed.")
            except (ValueError,RuntimeError): messages.warning(request,"Local access was removed. Revoke access in the provider account because remote revocation failed.")
        ProviderCredential.objects.filter(connector=c).delete();c.status="disconnected";c.secret_reference="";c.last_error=""
    elif action=="test":
        from .providers import execute_action
        old=c.status;c.status="connected";c.save(update_fields=["status"])
        try:
            result=execute_action(m.workspace.pk,{"connector_id":c.pk,"operation":"health","input":c.config});c.last_error=""
            if c.config.get("vendor") in {"xero","jira"}: messages.info(request,f"Authorized organisations or sites: {result}")
            else: messages.success(request,"Connection check passed.")
        except (ValueError,RuntimeError) as exc: c.status="disconnected";c.last_error=str(exc)[:500]
        c.last_checked=timezone.now()
    elif action=="pause": c.status="paused"
    c.save();ConnectorEvent.objects.create(connector=c,actor=request.user,action=action,detail={"status":c.status});return redirect("connector_list")

@login_required
def approval_inbox(request):
    m=_member(request);governance.refresh_expiry(m.workspace);qs=Approval.objects.filter(workspace=m.workspace).prefetch_related("stages__reviewer","stages__backup","stages__decided_by")
    if not m.can_manage: qs=qs.filter(requester=request.user)
    state=request.GET.get("state","");kind=request.GET.get("kind","")
    if state in {"pending","paused","approved","rejected","expired","cancelled"}: qs=qs.filter(state=state)
    if kind in {"publish","run"}: qs=qs.filter(kind=kind)
    return render(request,"automations/approvals.html",{"current":m,"approvals":qs.select_related("workflow","requester","approver").order_by("-created_at"),"reviewers":m.workspace.memberships.filter(role__in=["owner","admin"]).select_related("user"),"state_filter":state,"kind_filter":kind})

@login_required
@require_POST
def approval_action(request,approval_id):
    m=_member(request);get_object_or_404(Approval,pk=approval_id,workspace=m.workspace)
    try: governance.decide(approval_id,m.workspace,request.user,request.POST.get("action"),request.POST.get("reason", "")[:1000])
    except ValidationError as exc: messages.error(request,exc.messages[0])
    return redirect("approval_inbox")





