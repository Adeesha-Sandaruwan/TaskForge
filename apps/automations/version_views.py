from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404,redirect,render
from django.views.decorators.http import require_POST
from apps.workspaces.models import AuditEvent
from apps.workspaces.views import active_workspace,require_manager
from .models import Workflow,WorkflowVersion
@login_required
def version_compare(request,workflow_id):
 m=active_workspace(request);w=get_object_or_404(Workflow,pk=workflow_id,workspace=m.workspace);versions=list(w.versions.all()[:20]);return render(request,"automations/compare.html",{"current":m,"workflow":w,"versions":versions})
@login_required
@require_POST
def version_restore(request,workflow_id,version_id):
 m=active_workspace(request);require_manager(m);w=get_object_or_404(Workflow,pk=workflow_id,workspace=m.workspace);v=get_object_or_404(WorkflowVersion,pk=version_id,workflow=w);w.definition=v.definition;w.current_version+=1;w.state=Workflow.State.DRAFT;w.save(update_fields=["definition","current_version","state","updated_at"]);WorkflowVersion.objects.create(workflow=w,number=w.current_version,definition=w.definition,editor=request.user,note=f"Restored from v{v.number}");AuditEvent.objects.create(workspace=m.workspace,actor=request.user,action="workflow.version_restored",target=w.name,details={"source_version":v.number});return redirect("workflow_detail",workflow_id=w.pk)
