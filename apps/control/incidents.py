from datetime import timedelta
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from apps.automations.models import ExecutionJob
from apps.operations.notifications import notify
from apps.workspaces.models import Membership
from .models import Incident
from .releases import audit, manager


def scan_incidents():
    jobs=ExecutionJob.objects.filter(state="failed",created_at__gte=timezone.now()-timedelta(days=7),
                                     incident__isnull=True).select_related("workspace","workflow")
    for job in jobs:
        with transaction.atomic():
            owner=job.requested_by if Membership.objects.filter(workspace=job.workspace,user_id=job.requested_by_id).exists() else None
            incident,created=Incident.objects.get_or_create(job=job,defaults={"workspace":job.workspace,
                "title":f"Failed run: {job.workflow.name}"[:180],"severity":"medium","owner":owner,
                "details":f"Run #{job.pk} failed. Review the run timeline before retrying."})
            if created:
                users=Membership.objects.filter(workspace=job.workspace,role__in=["owner","admin"]).values_list("user_id",flat=True)
                notify(job.workspace,users,"incident",f"incident:{incident.pk}:opened","Incident opened",
                       incident.title,reverse("control_incident_detail",args=[incident.pk]))


def save_incident(form, workspace, user):
    manager(workspace,user)
    incident=form.save(commit=False)
    if incident.pk and incident.workspace_id != workspace.pk: raise ValueError("Invalid workspace.")
    incident.workspace=workspace
    if incident.state=="resolved" and not incident.resolution.strip():
        raise ValueError("Add a resolution before closing the incident.")
    incident.resolved_at=timezone.now() if incident.state=="resolved" else None
    incident.save()
    audit(workspace,user,"incident.updated",incident.title,state=incident.state,incident_id=incident.pk)
    if incident.owner_id and incident.state=="resolved":
        notify(workspace,[incident.owner_id],"incident",f"incident:{incident.pk}:resolved",
               "Incident resolved",incident.title,reverse("control_incident_detail",args=[incident.pk]))
    return incident

