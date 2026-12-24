from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from apps.workspaces.views import active_workspace
from .models import Workflow
@login_required
def workflow_documentation(request,workflow_id):
 m=active_workspace(request);w=get_object_or_404(Workflow,pk=workflow_id,workspace=m.workspace);lines=[f"# {w.name}","",w.description,f"Owner: {w.owner.email}",f"Risk: {w.get_risk_display()}",f"State: {w.get_state_display()}","", "## Steps"]
 for i,s in enumerate(w.definition.get("steps",[]),1): lines.append(f"{i}. **{s.get('name','Step')}** ({s.get('type','unknown')})"+(f" — field `{s.get('field')}` {s.get('operator','')} `{s.get('value','')}`" if s.get("field") else ""))
 lines += ["", "## Safety", "External actions require a provider adapter and separate approval. Simulations are sandbox-only."]
 return HttpResponse("\n".join(lines),content_type="text/markdown; charset=utf-8",headers={"Content-Disposition":f'attachment; filename="workflow-{w.pk}.md"'})
