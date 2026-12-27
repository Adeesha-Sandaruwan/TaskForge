from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from apps.workspaces.models import Membership
from .models import Approval, ApprovalPolicy, ApprovalStep, GovernanceEvent, ExecutionJob, Workflow


def event(workspace, actor, action, approval=None, reason="", **detail):
    return GovernanceEvent.objects.create(workspace=workspace, actor=actor, action=action, approval=approval, reason=reason[:1000], detail=detail)

def policy_for(workflow, amount=None):
    levels={"low":0,"medium":1,"high":2,"critical":3}
    candidates=ApprovalPolicy.objects.filter(workspace=workflow.workspace,active=True)
    matches=[p for p in candidates if levels.get(workflow.risk,0)>=levels.get(p.risk_level,3) or (amount is not None and p.amount_threshold is not None and amount>=p.amount_threshold)]
    return max(matches,key=lambda p:(p.approval_count,-p.expiry_hours),default=None)

def plan_amount(changes):
    amounts=[]
    for change in changes:
        data=change.get("input",{})
        for key in ("amount","total","value"):
            try:
                value=Decimal(str(data[key]))
                if value.is_finite() and value>=0: amounts.append(value)
            except (KeyError,InvalidOperation,TypeError): pass
    return max(amounts,default=None)

def create_request(workflow, requester, kind="publish", payload=None, plan=None, options=None):
    request_key=(options or {}).get("request_key") if kind=="run" else None
    if request_key:
        existing=Approval.objects.filter(request_key=request_key).first()
        if existing:
            if existing.workspace_id!=workflow.workspace_id or existing.requester_id!=requester.pk or existing.run_payload!=(payload or {}) or existing.run_plan!=(plan or []) or existing.version_number!=workflow.current_version:
                raise ValidationError("This run key was already used for a different request.")
            return existing
    amount=plan_amount(plan or []) if kind=="run" else None
    policy=policy_for(workflow,amount)
    roles=(policy.reviewer_roles or ["admin"]*max(1,policy.approval_count)) if policy else ["admin"]
    if not isinstance(roles,list) or not roles or len(roles)>5 or any(r not in {"admin","owner"} for r in roles): raise ValidationError("Approval policy needs one to five owner or admin stages.")
    members=Membership.objects.filter(workspace=workflow.workspace,role__in=["owner","admin"]).exclude(user=requester).select_related("user")
    if policy and policy.review_team: members=members.filter(team__iexact=policy.review_team)
    selected=[]
    for role in roles:
        member=next((m for m in members if m.user_id not in selected and (role=="admin" or m.role=="owner")),None)
        if not member: raise ValidationError("Add enough independent workspace admins or owners for this approval chain.")
        selected.append(member.user_id)
    backup_id=policy.backup_user_id if policy else None
    if backup_id and (backup_id==requester.pk or backup_id in selected or not members.filter(user_id=backup_id).exists()): backup_id=None
    now=timezone.now(); hours=policy.expiry_hours if policy else 72; escalation=policy.escalation_hours if policy else 24
    with transaction.atomic():
        approval=Approval.objects.create(workspace=workflow.workspace,workflow=workflow,requester=requester,approver_id=selected[0],backup_approver_id=backup_id,kind=kind,request_key=request_key,version_number=workflow.current_version,reason="Publish workflow" if kind=="publish" else "Run reviewed workflow actions",amount=amount,expires_at=now+timedelta(hours=hours),run_payload=payload or {},run_plan=plan or [],run_options=options or {})
        for i,(user_id,role) in enumerate(zip(selected,roles)):
            ApprovalStep.objects.create(approval=approval,position=i+1,reviewer_id=user_id,backup_id=backup_id,role=role,team=policy.review_team if policy else "",state="pending" if i==0 else "waiting",due_at=now+timedelta(hours=min(hours,escalation)*(i+1)))
        event(workflow.workspace,requester,"approval.requested",approval,kind=kind,version=workflow.current_version)
    return approval

def refresh_expiry(workspace):
    now=timezone.now()
    for a in Approval.objects.filter(workspace=workspace,state__in=["pending","paused"]):
        if a.expires_at and a.expires_at<=now:
            with transaction.atomic():
                changed=Approval.objects.filter(pk=a.pk,state__in=["pending","paused"]).update(state="expired")
                if changed: event(workspace,None,"approval.expired",a)
        elif a.state=="pending":
            stage=a.stages.filter(state="pending",due_at__lte=now,escalated_at__isnull=True).first()
            if stage:
                stage.escalated_at=now;stage.save(update_fields=["escalated_at"]);event(workspace,None,"approval.escalated",a,stage=stage.position)

def decide(approval_id, workspace, user, action, reason):
    if action not in {"approve","reject"} or not reason.strip(): raise ValidationError("Choose a decision and enter a reason.")
    with transaction.atomic():
        a=Approval.objects.select_for_update().select_related("workflow").get(pk=approval_id,workspace=workspace)
        if a.state!="pending" or a.requester_id==user.pk: raise PermissionDenied
        if not Membership.objects.filter(workspace=workspace,user=user,role__in=["owner","admin"]).exists(): raise PermissionDenied
        if a.expires_at and a.expires_at<=timezone.now():
            a.state="expired";a.save(update_fields=["state"]);event(workspace,user,"approval.expired",a);return a
        w=Workflow.objects.select_for_update().get(pk=a.workflow_id,workspace=workspace) if a.workflow_id else None
        if not w or w.current_version!=a.version_number or (a.kind=="publish" and w.state!="pending") or (a.kind=="run" and w.state!="published"): raise PermissionDenied("Workflow version or state changed.")
        stage=a.stages.filter(state="pending").first()
        if not stage or not (stage.reviewer_id==user.pk or (stage.escalated_at and stage.backup_id==user.pk)): raise PermissionDenied
        membership=Membership.objects.filter(workspace=workspace,user=user).first()
        if not membership or (stage.role=="owner" and membership.role!="owner") or (stage.team and membership.team.casefold()!=stage.team.casefold()): raise PermissionDenied
        if a.stages.filter(decided_by=user).exists(): raise PermissionDenied
        stage.state="approved" if action=="approve" else "rejected";stage.decided_by=user;stage.decided_at=timezone.now();stage.reason=reason[:1000];stage.save()
        event(workspace,user,"approval."+stage.state,a,reason,stage=stage.position)
        if action=="reject": a.state="rejected"
        else:
            next_stage=a.stages.filter(state="waiting").first()
            if next_stage: next_stage.state="pending";next_stage.save(update_fields=["state"])
            else: a.state="approved"
        if a.state!="pending":
            a.review_reason=reason[:1000];a.reviewed_at=timezone.now()
            if a.state=="approved" and a.kind=="publish": w.state="published";w.save(update_fields=["state"])
            if a.state=="approved" and a.kind=="run":
                if w.emergency_stopped or workspace.automation_emergency_stopped: raise PermissionDenied("Execution is stopped.")
                from django.utils.dateparse import parse_datetime
                run_at=parse_datetime(a.run_options.get("run_at", "")) or timezone.now()
                ExecutionJob.objects.get_or_create(idempotency_key=f"approval:{a.pk}",defaults={"workflow":w,"workspace":workspace,"requested_by":a.requester,"input_data":a.run_payload,"planned_changes":a.run_plan,"version_number":a.version_number,"definition_snapshot":w.definition,"run_at":run_at})
        a.save();return a
