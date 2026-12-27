import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone

class Workflow(models.Model):
    class State(models.TextChoices): DRAFT="draft","Draft"; PENDING="pending","Pending approval"; PUBLISHED="published","Published"; PAUSED="paused","Paused"
    workspace=models.ForeignKey("workspaces.Workspace",on_delete=models.CASCADE,related_name="workflows")
    name=models.CharField(max_length=160); description=models.TextField(blank=True); definition=models.JSONField(default=dict)
    owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="owned_workflows")
    risk=models.CharField(max_length=16,default="medium",choices=[("low","Low"),("medium","Medium"),("high","High"),("critical","Critical")])
    state=models.CharField(max_length=16,choices=State.choices,default=State.DRAFT); emergency_stopped=models.BooleanField(default=False)
    current_version=models.PositiveIntegerField(default=0); created_at=models.DateTimeField(auto_now_add=True); updated_at=models.DateTimeField(auto_now=True)
    class Meta: ordering=["-updated_at"]
class WorkflowVersion(models.Model):
    workflow=models.ForeignKey(Workflow,on_delete=models.CASCADE,related_name="versions"); number=models.PositiveIntegerField(); definition=models.JSONField(); editor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT); note=models.CharField(max_length=240,blank=True); created_at=models.DateTimeField(auto_now_add=True)
    class Meta: constraints=[models.UniqueConstraint(fields=["workflow","number"],name="unique_workflow_version")]; ordering=["-number"]
class WorkflowTemplate(models.Model):
    workspace=models.ForeignKey("workspaces.Workspace",null=True,blank=True,on_delete=models.CASCADE,related_name="workflow_templates")
    name=models.CharField(max_length=140);description=models.TextField(blank=True);definition=models.JSONField(default=dict);is_public=models.BooleanField(default=False);created_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL);created_at=models.DateTimeField(auto_now_add=True)
    class Meta: ordering=["name"]
class ActionTemplate(models.Model):
    workspace=models.ForeignKey("workspaces.Workspace",on_delete=models.CASCADE,related_name="action_templates");name=models.CharField(max_length=120);connector_type=models.CharField(max_length=24);schema=models.JSONField(default=dict);created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT);created_at=models.DateTimeField(auto_now_add=True)
class Connector(models.Model):
    emergency_stopped=models.BooleanField(default=False)
    PROVIDERS=[(x,x.replace("_"," ").title()) for x in ["email","calendar","cloud_storage","spreadsheet","crm","helpdesk","accounting","project_tool","webhook","generic_api"]]
    workspace=models.ForeignKey("workspaces.Workspace",on_delete=models.CASCADE,related_name="connectors"); provider=models.CharField(max_length=24,choices=PROVIDERS); name=models.CharField(max_length=120); status=models.CharField(max_length=16,default="disconnected"); permissions=models.JSONField(default=list); config=models.JSONField(default=dict,blank=True); secret_reference=models.CharField(max_length=180,blank=True,help_text="Reference to a server-side secret; never store provider tokens here."); last_checked=models.DateTimeField(null=True,blank=True); last_error=models.CharField(max_length=500,blank=True); created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT); created_at=models.DateTimeField(auto_now_add=True)
class ConnectorEvent(models.Model):
    connector=models.ForeignKey(Connector,on_delete=models.CASCADE,related_name="events"); actor=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL); action=models.CharField(max_length=40); detail=models.JSONField(default=dict); created_at=models.DateTimeField(auto_now_add=True)
class Approval(models.Model):
    request_key=models.CharField(max_length=100,unique=True,null=True,blank=True)
    kind=models.CharField(max_length=16,default="publish",choices=[("publish","Publish workflow"),("run","Run workflow")])
    run_payload=models.JSONField(default=dict)
    run_plan=models.JSONField(default=list)
    run_options=models.JSONField(default=dict)
    version_number=models.PositiveIntegerField(null=True,blank=True)
    STATES=[("pending","Pending"),("approved","Approved"),("rejected","Rejected"),("expired","Expired"),("cancelled","Cancelled")]
    workspace=models.ForeignKey("workspaces.Workspace",on_delete=models.CASCADE,related_name="automation_approvals"); workflow=models.ForeignKey(Workflow,null=True,blank=True,on_delete=models.CASCADE,related_name="approvals"); requester=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="approval_requests"); approver=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT,related_name="approvals_to_review"); backup_approver=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT,related_name="backup_approvals"); state=models.CharField(max_length=12,choices=STATES,default="pending"); reason=models.TextField(blank=True); review_reason=models.TextField(blank=True); expires_at=models.DateTimeField(null=True,blank=True); reviewed_at=models.DateTimeField(null=True,blank=True); created_at=models.DateTimeField(auto_now_add=True); amount=models.DecimalField(max_digits=12,decimal_places=2,null=True,blank=True)
class ApprovalPolicy(models.Model):
    review_team=models.CharField(max_length=120,blank=True)
    reviewer_roles=models.JSONField(default=list,blank=True)
    backup_user=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name="policy_backups")
    escalation_hours=models.PositiveSmallIntegerField(default=24)
    workspace=models.ForeignKey("workspaces.Workspace",on_delete=models.CASCADE,related_name="approval_policies");risk_level=models.CharField(max_length=16,choices=[("medium","Medium"),("high","High"),("critical","Critical")],default="high");amount_threshold=models.DecimalField(max_digits=12,decimal_places=2,null=True,blank=True);approval_count=models.PositiveSmallIntegerField(default=1);expiry_hours=models.PositiveSmallIntegerField(default=72);active=models.BooleanField(default=True)
class Simulation(models.Model):
    workflow=models.ForeignKey(Workflow,on_delete=models.CASCADE,related_name="simulations"); actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT); sample=models.JSONField(default=dict); result=models.JSONField(default=dict); created_at=models.DateTimeField(auto_now_add=True)

from django.db import models
from django.conf import settings
from django.utils import timezone
from .models import Workflow

class ExecutionJob(models.Model):
    planned_changes=models.JSONField(default=list)
    version_number=models.PositiveIntegerField(default=0)
    definition_snapshot=models.JSONField(default=dict)
    lease_until=models.DateTimeField(null=True,blank=True)
    lease_token=models.CharField(max_length=64,blank=True)
    STATES=[("queued","Queued"),("running","Running"),("retrying","Retrying"),("succeeded","Succeeded"),("failed","Failed"),("cancelled","Cancelled"),("paused","Paused")]
    workflow=models.ForeignKey(Workflow,on_delete=models.CASCADE,related_name="jobs")
    workspace=models.ForeignKey("workspaces.Workspace",on_delete=models.CASCADE,related_name="workflow_jobs")
    idempotency_key=models.CharField(max_length=100,unique=True)
    input_data=models.JSONField(default=dict)
    output_data=models.JSONField(default=dict)
    state=models.CharField(max_length=16,choices=STATES,default="queued")
    attempts=models.PositiveSmallIntegerField(default=0)
    max_attempts=models.PositiveSmallIntegerField(default=3)
    run_at=models.DateTimeField(default=timezone.now)
    started_at=models.DateTimeField(null=True,blank=True)
    finished_at=models.DateTimeField(null=True,blank=True)
    error=models.TextField(blank=True)
    requested_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)

class StepReceipt(models.Model):
    job=models.ForeignKey(ExecutionJob,on_delete=models.CASCADE,related_name="receipts")
    step_key=models.CharField(max_length=200)
    state=models.CharField(max_length=16,default="started")
    result=models.JSONField(default=dict)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["job","step_key"],name="unique_job_step_receipt")]

class ApprovalStep(models.Model):
    team=models.CharField(max_length=120,blank=True)
    approval=models.ForeignKey(Approval,on_delete=models.CASCADE,related_name="stages")
    position=models.PositiveSmallIntegerField()
    reviewer=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT,related_name="automation_review_stages")
    backup=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.PROTECT,related_name="automation_backup_stages")
    role=models.CharField(max_length=16,default="admin")
    state=models.CharField(max_length=16,default="waiting")
    due_at=models.DateTimeField(null=True,blank=True)
    escalated_at=models.DateTimeField(null=True,blank=True)
    decided_by=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL,related_name="automation_decisions")
    decided_at=models.DateTimeField(null=True,blank=True)
    reason=models.TextField(blank=True)
    class Meta:
        ordering=["position"]
        constraints=[models.UniqueConstraint(fields=["approval","position"],name="unique_approval_stage")]

class GovernanceEvent(models.Model):
    workspace=models.ForeignKey("workspaces.Workspace",on_delete=models.CASCADE,related_name="governance_events")
    approval=models.ForeignKey(Approval,null=True,blank=True,on_delete=models.SET_NULL,related_name="events")
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,on_delete=models.SET_NULL)
    action=models.CharField(max_length=48)
    reason=models.CharField(max_length=1000,blank=True)
    detail=models.JSONField(default=dict)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: ordering=["-created_at"]

class ProviderCredential(models.Model):
    connector=models.OneToOneField(Connector,on_delete=models.CASCADE,related_name="credential")
    ciphertext=models.TextField()
    expires_at=models.DateTimeField(null=True,blank=True)
    updated_at=models.DateTimeField(auto_now=True)

class WebhookSubscription(models.Model):
    workspace=models.ForeignKey("workspaces.Workspace",on_delete=models.CASCADE,related_name="workflow_webhooks")
    workflow=models.ForeignKey(Workflow,on_delete=models.CASCADE,related_name="webhooks")
    secret_ciphertext=models.TextField()
    active=models.BooleanField(default=True)
    created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)

class WebhookDelivery(models.Model):
    subscription=models.ForeignKey(WebhookSubscription,on_delete=models.CASCADE,related_name="deliveries")
    event_id=models.CharField(max_length=120)
    approval=models.ForeignKey(Approval,null=True,on_delete=models.SET_NULL)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["subscription","event_id"],name="unique_webhook_delivery")]
