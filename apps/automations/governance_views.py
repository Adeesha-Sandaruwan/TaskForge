from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404,redirect,render
from django.views.decorators.http import require_http_methods,require_POST
from apps.workspaces.views import active_workspace,require_manager
from .models import ApprovalPolicy
from .governance_forms import PolicyForm
from .governance import event

@login_required
@require_http_methods(["GET","POST"])
def policy_settings(request):
    m=active_workspace(request);require_manager(m)
    policy=None
    if request.GET.get("edit"): policy=get_object_or_404(ApprovalPolicy,pk=request.GET["edit"],workspace=m.workspace)
    form=PolicyForm(request.POST or None,instance=policy,workspace=m.workspace,initial={"roles":", ".join(policy.reviewer_roles) if policy else "admin"})
    if request.method=="POST" and form.is_valid():
        obj=form.save(commit=False);obj.workspace=m.workspace;obj.save();event(m.workspace,request.user,"policy.saved",policy_id=obj.pk);messages.success(request,"Approval policy saved.");return redirect("approval_policies")
    return render(request,"automations/policies.html",{"current":m,"form":form,"policies":ApprovalPolicy.objects.filter(workspace=m.workspace)})
