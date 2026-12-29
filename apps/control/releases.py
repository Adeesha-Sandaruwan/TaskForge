from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from apps.automations.models import Workflow, WorkflowVersion
from apps.workspaces.models import AuditEvent, Membership
from .models import Environment, Release


def manager(workspace, user):
    if not Membership.objects.filter(workspace=workspace, user=user, role__in=["owner","admin"]).exists():
        raise PermissionDenied


def audit(workspace, user, action, target, **details):
    AuditEvent.objects.create(workspace=workspace, actor=user, action=action, target=str(target)[:180], details=details)


def propose_release(environment, workflow, user, summary, previous=None):
    workspace = environment.workspace
    manager(workspace, user)
    if workflow.workspace_id != workspace.pk or workflow.state != "published" or not environment.enabled:
        raise ValidationError("Choose a published workflow and enabled environment.")
    if previous:
        if previous.environment_id != environment.pk or previous.workflow_id != workflow.pk or previous.state != "superseded":
            raise ValidationError("Choose an earlier release in this environment.")
        version, definition, risk = previous.source_version, previous.definition, previous.risk
    else:
        source = WorkflowVersion.objects.filter(workflow=workflow, number=workflow.current_version).first()
        if not source: raise ValidationError("The published version is unavailable.")
        version, definition, risk = source.number, source.definition, workflow.risk
    release = Release.objects.create(environment=environment, workflow=workflow, source_version=version,
        definition=definition, risk=risk, summary=summary[:240], proposed_by=user)
    audit(workspace, user, "release.proposed", workflow.name, release_id=release.pk)
    return release


@transaction.atomic
def review_release(release_id, workspace, user, approve, reason):
    manager(workspace, user)
    release = Release.objects.select_for_update().select_related("workflow", "environment").get(pk=release_id, environment__workspace=workspace)
    Environment.objects.select_for_update().get(pk=release.environment_id)
    if release.state != "pending" or release.proposed_by_id == user.pk:
        raise PermissionDenied("An independent manager must review a pending release.")
    if not reason.strip(): raise ValidationError("Enter a review reason.")
    if approve:
        if not release.environment.enabled or release.workflow.state != "published" or release.workflow.emergency_stopped or workspace.automation_emergency_stopped:
            raise ValidationError("The workflow or environment is stopped.")
        Release.objects.filter(environment=release.environment, workflow=release.workflow, state="active").update(state="superseded")
    release.state = "active" if approve else "rejected"
    release.reviewed_by = user
    release.review_reason = reason[:500]
    release.reviewed_at = timezone.now()
    release.save()
    audit(workspace, user, "release."+release.state, release.workflow.name, release_id=release.pk)
    return release

