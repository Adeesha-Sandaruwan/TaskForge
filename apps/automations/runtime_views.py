import hashlib
import json
from copy import deepcopy
from datetime import timedelta,datetime
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404,redirect,render
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.workspaces.views import active_workspace,require_manager
from .engine import evaluate
from .models import ExecutionJob,Workflow
from . import governance
from django.core.exceptions import ValidationError
from django.contrib import messages
@login_required
@require_POST
def enqueue_job(request,workflow_id):
    m=active_workspace(request);require_manager(m);w=get_object_or_404(Workflow,pk=workflow_id,workspace=m.workspace)
    if w.state!="published" or w.emergency_stopped or m.workspace.automation_emergency_stopped: raise PermissionDenied("Workflow must be published and not stopped.")
    try: preview=signing.loads(request.POST.get("preview_token",""),salt="workflow-preview",max_age=900)
    except signing.BadSignature: raise PermissionDenied("Preview this run again before queueing it.")
    if not preview.get("valid") or preview.get("workflow")!=w.pk or preview.get("version")!=w.current_version or preview.get("user")!=request.user.pk or preview.get("workspace")!=m.workspace.pk:
        raise PermissionDenied("The preview no longer matches this workflow.")
    payload=preview["input"];raw=json.dumps(payload,sort_keys=True)
    supplied=request.POST.get("idempotency_key","").strip() or raw
    key=hashlib.sha256(f"{m.workspace.pk}:{w.pk}:{supplied}".encode()).hexdigest()
    run_at=timezone.now()+timedelta(seconds=3)
    if request.POST.get("run_at"):
        try: run_at=timezone.make_aware(datetime.fromisoformat(request.POST["run_at"]))
        except ValueError: raise PermissionDenied("Choose a valid schedule time.")
    if not isinstance(payload,dict): raise PermissionDenied("Input must be a JSON object.")
    if preview.get("changes") or w.risk in {"high","critical"}:
        try:
            approval=governance.create_request(w,request.user,"run",payload,preview.get("changes",[]),{"run_at":run_at.isoformat(),"request_key":key})
        except ValidationError as exc:
            messages.error(request,exc.messages[0]);return redirect("workflow_detail",workflow_id=w.pk)
        messages.success(request,"Run sent for independent approval.");return redirect("approval_inbox")
    job,created=ExecutionJob.objects.get_or_create(idempotency_key=key,defaults={"workflow":w,"workspace":m.workspace,"input_data":payload,"requested_by":request.user,"run_at":run_at,"version_number":w.current_version,"definition_snapshot":deepcopy(w.definition),"planned_changes":preview.get("changes",[])})
    if not created and job.input_data != payload: raise PermissionDenied("This run key was already used with different input.")
    return redirect("workflow_detail",workflow_id=w.pk)
@login_required
@require_POST
def preview_job(request,workflow_id):
    m=active_workspace(request);require_manager(m);w=get_object_or_404(Workflow,pk=workflow_id,workspace=m.workspace)
    import json
    try:data=json.loads(request.POST.get("sample_payload","{}"))
    except json.JSONDecodeError:data={"_invalid":True}
    try: result=evaluate(w.definition.get("steps",[]),data)
    except ValueError as exc: raise PermissionDenied(str(exc))
    from .providers import validate_action
    from .models import Connector
    for change in result["changes"]:
        c=get_object_or_404(Connector,pk=change.get("connector_id"),workspace=m.workspace,status="connected")
        try: validate_action(c,change["operation"],change["input"])
        except ValueError as exc: raise PermissionDenied(str(exc))
    token=signing.dumps({"workflow":w.pk,"version":w.current_version,"workspace":m.workspace.pk,"user":request.user.pk,"input":data,"changes":result["changes"],"valid":result["state"]=="succeeded"},salt="workflow-preview")
    return render(request,"automations/preview.html",{"current":m,"workflow":w,"result":result,"preview_token":token})

@login_required
@require_POST
def control_job(request,job_id):
    from django.db import transaction
    m=active_workspace(request);require_manager(m)
    with transaction.atomic():
        job=get_object_or_404(ExecutionJob.objects.select_for_update(),pk=job_id,workspace=m.workspace)
        action=request.POST.get("action")
        if action=="pause" and job.state in {"queued","retrying","running"}: job.state="paused"
        elif action=="cancel" and job.state in {"queued","retrying","running","paused"}: job.state="cancelled"
        elif action=="resume" and job.state=="paused":
            if job.receipts.filter(state="started").exists(): raise PermissionDenied("Check the provider outcome before resuming.")
            job.state="queued";job.run_at=timezone.now()
        else: raise PermissionDenied("This action is not available for this job.")
        job.lease_token="";job.lease_until=None;job.save()
    return redirect("workflow_detail",workflow_id=job.workflow_id)


