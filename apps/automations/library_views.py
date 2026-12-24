from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404,redirect,render
from django.views.decorators.http import require_POST
from apps.workspaces.views import active_workspace,require_manager
from .models import ActionTemplate,WorkflowTemplate,Workflow,WorkflowVersion
@login_required
def template_library(request):
 m=active_workspace(request);return render(request,"automations/templates.html",{"current":m,"templates":WorkflowTemplate.objects.filter(workspace__isnull=True)|WorkflowTemplate.objects.filter(workspace=m.workspace),"actions":ActionTemplate.objects.filter(workspace=m.workspace)})
@login_required
@require_POST
def use_template(request,template_id):
 m=active_workspace(request);require_manager(m);t=get_object_or_404(WorkflowTemplate.objects.filter(workspace__isnull=True)|WorkflowTemplate.objects.filter(workspace=m.workspace),pk=template_id);w=Workflow.objects.create(workspace=m.workspace,name=t.name,description=t.description,definition=t.definition,owner=request.user);w.current_version=1;w.save(update_fields=["current_version"]);WorkflowVersion.objects.create(workflow=w,number=1,definition=w.definition,editor=request.user,note=f"Created from template {t.name}");return redirect("workflow_detail",workflow_id=w.pk)
