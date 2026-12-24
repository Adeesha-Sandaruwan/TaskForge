import hashlib
import json
from datetime import timedelta,datetime
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404,redirect,render
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.workspaces.views import active_workspace,require_manager
from .engine import evaluate
from .models import ExecutionJob,Workflow
@login_required
@require_POST
def enqueue_job(request,workflow_id):
    m=active_workspace(request);require_manager(m);w=get_object_or_404(Workflow,pk=workflow_id,workspace=m.workspace)
    if w.state!="published" or w.emergency_stopped or m.workspace.automation_emergency_stopped: raise PermissionDenied("Workflow must be published and not stopped.")
    raw=request.POST.get("sample_payload","{}")
    try: payload=json.loads(raw)
    except json.JSONDecodeError: raise PermissionDenied("Input must be valid JSON.")
    key=request.POST.get("idempotency_key","").strip() or hashlib.sha256(f"{w.pk}:{request.user.pk}:{raw}".encode()).hexdigest()
    run_at=timezone.now()+timedelta(seconds=3)`r`n    if request.POST.get("run_at"):`r`n        try: run_at=timezone.make_aware(datetime.fromisoformat(request.POST["run_at"]))`r`n        except ValueError: raise PermissionDenied("Choose a valid schedule time.")`r`n    job,created=ExecutionJob.objects.get_or_create(idempotency_key=key,defaults={"workflow":w,"workspace":m.workspace,"input_data":payload,"requested_by":request.user,"run_at":run_at})
    return redirect("workflow_detail",workflow_id=w.pk)
@login_required
@require_POST
def preview_job(request,workflow_id):
    m=active_workspace(request);w=get_object_or_404(Workflow,pk=workflow_id,workspace=m.workspace)
    import json
    try:data=json.loads(request.POST.get("sample_payload","{}"))
    except json.JSONDecodeError:data={"_invalid":True}
    result=evaluate(w.definition.get("steps",[]),data)
    return render(request,"automations/detail.html",{"current":m,"workflow":w,"form":None,"result":result,"preview_only":True,"simulations":w.simulations.all()[:5]})


