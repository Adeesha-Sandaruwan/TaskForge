from django.db import transaction
from django.utils import timezone
from .models import ExecutionJob,Workflow,Connector
from .governance import event

@transaction.atomic
def set_stop(workspace,actor,scope,object_id=None,stopped=True,reason=""):
    jobs=ExecutionJob.objects.filter(workspace=workspace,state__in=["queued","retrying","running"])
    if scope=="workspace":
        workspace.automation_emergency_stopped=stopped;workspace.save(update_fields=["automation_emergency_stopped"])
    elif scope=="workflow":
        w=Workflow.objects.select_for_update().get(workspace=workspace,pk=object_id);w.emergency_stopped=stopped
        if stopped: w.state="paused"
        elif w.state=="paused": w.state="draft"
        w.save();jobs=jobs.filter(workflow=w)
    elif scope=="connector":
        c=Connector.objects.select_for_update().get(workspace=workspace,pk=object_id)
        c.emergency_stopped=stopped
        c.status="paused" if stopped else ("connected" if hasattr(c,"credential") or c.provider=="generic_api" else "disconnected")
        c.save(update_fields=["status","emergency_stopped"])
        # A workflow may reference a connector through nested paths. Pause all workspace jobs conservatively.
    else: raise ValueError("Unknown stop scope.")
    if stopped: jobs.update(state="paused",lease_token="",lease_until=None,error="Paused by emergency stop. Review before resuming.")
    event(workspace,actor,"emergency.stop" if stopped else "emergency.release",reason=reason,scope=scope,object_id=object_id)
