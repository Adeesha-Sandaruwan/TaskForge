import secrets
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from .engine import evaluate
from .models import ExecutionJob, StepReceipt

class UncertainAction(RuntimeError): pass

def claim_job():
    now=timezone.now()
    with transaction.atomic():
        stale=ExecutionJob.objects.select_for_update().filter(state="running",lease_until__lt=now)
        for job in stale:
            if job.receipts.filter(state="started").exists():
                job.state="failed";job.error="A provider action may have completed. Check the provider before restarting."
            else: job.state="retrying" if job.attempts<job.max_attempts else "failed"
            job.lease_token="";job.lease_until=None;job.save()
        job=ExecutionJob.objects.select_for_update(skip_locked=True).filter(state__in=["queued","retrying"],run_at__lte=now,workflow__state="published",workflow__emergency_stopped=False,workspace__automation_emergency_stopped=False).order_by("run_at").first()
        if not job: return None
        job.state="running";job.attempts+=1;job.started_at=now;job.lease_token=secrets.token_hex(24);job.lease_until=now+timedelta(minutes=10);job.save()
        return job

def run_job(job):
    from .providers import execute_action
    def dispatch(change):
        current=ExecutionJob.objects.select_related("workflow","workspace").get(pk=job.pk)
        if current.state!="running" or current.lease_token!=job.lease_token or current.workflow.state!="published" or current.workflow.emergency_stopped or current.workspace.automation_emergency_stopped:
            raise RuntimeError("Execution stopped.")
        receipt,created=StepReceipt.objects.get_or_create(job=job,step_key=change["key"])
        if not created:
            if receipt.state=="done": return receipt.result
            raise UncertainAction("Previous action outcome is unknown. Check the provider before restarting.")
        try: result=execute_action(job.workspace_id,change,job.pk)
        except Exception as exc: raise UncertainAction("Provider outcome is uncertain. Check the connection before restarting.") from exc
        receipt.state="done";receipt.result=result;receipt.save(update_fields=["state","result"]);return result
    result=evaluate(job.definition_snapshot.get("steps",[]),job.input_data,executor=dispatch)
    with transaction.atomic():
        current=ExecutionJob.objects.select_for_update().get(pk=job.pk)
        if current.lease_token!=job.lease_token or current.state!="running": return
        current.output_data=result;current.state="succeeded" if result["state"]=="succeeded" else "failed"
        current.error="" if current.state=="succeeded" else next((x.get("error", "Workflow failed.") for x in reversed(result["logs"]) if x.get("status")=="failed"),"Workflow failed.")
        current.finished_at=timezone.now();current.lease_token="";current.lease_until=None;current.save()
