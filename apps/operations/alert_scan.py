from datetime import timedelta
from django.urls import reverse
from django.utils import timezone
from apps.automations.models import Approval, ExecutionJob, ProviderCredential
from apps.automations.secrets import unseal
from django.core.exceptions import ImproperlyConfigured
from django.db.models import Q
from apps.workspaces.models import Membership
from .notifications import notify


def scan_alerts():
    now = timezone.now()
    recent = now-timedelta(days=7)
    for job in ExecutionJob.objects.filter(
        Q(finished_at__gte=recent) | Q(finished_at__isnull=True, created_at__gte=recent),
        state="failed",
    ).select_related("workspace", "workflow"):
        notify(job.workspace, [job.requested_by_id], "failure", f"job:{job.pk}:failed:{job.attempts}",
               "Workflow run failed", f"{job.workflow.name} needs attention.",
               reverse("ops_run_detail", args=[job.pk]))
    for approval in Approval.objects.filter(state="pending").select_related("workspace", "workflow"):
        stage = approval.stages.filter(state="pending").first()
        if not stage: continue
        path = reverse("approval_inbox")
        notify(approval.workspace, [stage.reviewer_id] if stage.reviewer_id else [],
               "approval", f"approval:{approval.pk}:stage:{stage.pk}",
               "Approval needs review", "A workflow request is waiting for your decision.", path)
        if stage.escalated_at:
            recipients = [stage.reviewer_id] if stage.reviewer_id else []
            if stage.backup_id: recipients.append(stage.backup_id)
            notify(approval.workspace, recipients, "escalation", f"approval:{approval.pk}:escalated:{stage.pk}",
                   "Approval escalated", "A review deadline has passed. Check the approval inbox.", path)
    credentials = ProviderCredential.objects.filter(
        connector__status="connected", expires_at__lte=now+timedelta(hours=24)
    ).select_related("connector__workspace")
    for credential in credentials:
        try: tokens = unseal(credential.ciphertext)
        except ImproperlyConfigured: continue
        if tokens.get("refresh_token"): continue
        connector = credential.connector
        managers = Membership.objects.filter(workspace=connector.workspace, role__in=["owner", "admin"]).values_list("user_id", flat=True)
        notify(connector.workspace, managers, "expiry",
               f"connector:{connector.pk}:expiry:{credential.expires_at.isoformat()}",
               "Connection needs renewal", f"Reconnect {connector.name} before access expires.",
               reverse("connector_list"))

