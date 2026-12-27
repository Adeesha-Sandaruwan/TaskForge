from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404,redirect,render
from django.views.decorators.http import require_http_methods,require_POST
from apps.workspaces.views import active_workspace,require_manager
from .models import ApprovalPolicy,Workflow,Connector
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

@login_required
@require_POST
def approval_control(request,approval_id):
    from django.db import transaction
    from django.utils import timezone
    from apps.workspaces.models import Membership
    from .models import Approval,ApprovalStep
    m=active_workspace(request)
    if not m: raise PermissionDenied
    reason=request.POST.get("reason","").strip()[:1000];action=request.POST.get("action")
    if not reason: messages.error(request,"Enter a reason for this change.");return redirect("approval_inbox")
    with transaction.atomic():
        a=get_object_or_404(Approval.objects.select_for_update(),pk=approval_id,workspace=m.workspace)
        if action=="delegate" and a.state=="pending":
            step=a.stages.filter(state="pending").first()
            if not step or request.user.pk not in {step.reviewer_id,step.backup_id if step.escalated_at else None} or request.user.pk==a.requester_id: raise PermissionDenied
            target=Membership.objects.filter(workspace=m.workspace,role__in=["owner","admin"],user_id=request.POST.get("user_id")).first()
            used=set(a.stages.values_list("reviewer_id",flat=True))|set(a.stages.values_list("decided_by_id",flat=True))|{a.requester_id}
            if not target or target.user_id in used: raise PermissionDenied
            if (step.role=="owner" and target.role!="owner") or (step.team and target.team.casefold()!=step.team.casefold()): raise PermissionDenied
            step.reviewer_id=target.user_id;step.backup_id=None;step.escalated_at=None;step.save()
        elif action in {"pause","resume","cancel"}:
            if request.user.pk!=a.requester_id and not m.can_manage: raise PermissionDenied
            if action=="pause" and a.state=="pending": a.state="paused"
            elif action=="resume" and a.state=="paused": a.state="expired" if a.expires_at and a.expires_at<=timezone.now() else "pending"
            elif action=="cancel" and a.state in {"pending","paused"}: a.state="cancelled"
            else: raise PermissionDenied
            a.save(update_fields=["state"])
        else: raise PermissionDenied
        event(m.workspace,request.user,"approval."+action,a,reason)
    return redirect("approval_inbox")

@login_required
@require_POST
def emergency_control(request):
    from .stops import set_stop
    m=active_workspace(request);require_manager(m)
    scope=request.POST.get("scope");action=request.POST.get("action");reason=request.POST.get("reason","").strip()[:1000]
    if action not in {"stop","release"} or not reason: raise PermissionDenied("Enter a reason for the stop control.")
    try: set_stop(m.workspace,request.user,scope,request.POST.get("object_id") or None,action=="stop",reason)
    except (ValueError,Workflow.DoesNotExist,Connector.DoesNotExist): raise PermissionDenied
    return redirect("workflow_list")

