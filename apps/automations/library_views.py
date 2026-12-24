from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404,redirect,render
from django.views.decorators.http import require_POST
from apps.workspaces.views import active_workspace,require_manager
from .models import ActionTemplate,WorkflowTemplate,Workflow,WorkflowVersion
@login_required
def template_library(request):
 m=active_workspace(request);form=ActionTemplateForm(request.POST or None);q=request.GET.get("q","").strip();templates=WorkflowTemplate.objects.filter(workspace__isnull=True)|WorkflowTemplate.objects.filter(workspace=m.workspace);templates=templates.filter(name__icontains=q) if q else templates
 if request.method=="POST":
  require_manager(m)
  if form.is_valid(): a=form.save(commit=False);a.workspace=m.workspace;a.created_by=request.user;a.save();return redirect("workflow_templates")
 return render(request,"automations/templates.html",{"current":m,"templates":templates,"actions":ActionTemplate.objects.filter(workspace=m.workspace),"form":form,"q":q})
@login_required
@require_POST
def use_template(request,template_id):
 m=active_workspace(request);require_manager(m);t=get_object_or_404(WorkflowTemplate.objects.filter(workspace__isnull=True)|WorkflowTemplate.objects.filter(workspace=m.workspace),pk=template_id);w=Workflow.objects.create(workspace=m.workspace,name=t.name,description=t.description,definition=t.definition,owner=request.user);w.current_version=1;w.save(update_fields=["current_version"]);WorkflowVersion.objects.create(workflow=w,number=1,definition=w.definition,editor=request.user,note=f"Created from template {t.name}");return redirect("workflow_detail",workflow_id=w.pk)
from .action_forms import ActionTemplateForm
