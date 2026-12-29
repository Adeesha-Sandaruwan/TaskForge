import secrets
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from .engine import evaluate
from .models import ExecutionJob, StepReceipt
from .secrets import seal,unseal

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
    from apps.control.usage import reserve_usage
    try:
        reserve_usage(job.workspace_id, "workflow", f"workflow:{job.pk}")
    except ValueError as exc:
        ExecutionJob.objects.filter(pk=job.pk, lease_token=job.lease_token, state="running").update(
            state="failed", error=str(exc), finished_at=timezone.now(), lease_token="", lease_until=None)
        return
    from .providers import execute_action
    from .providers.http import ProviderError
    def dispatch(change):
        if change not in job.planned_changes:
            raise RuntimeError("Action differs from the reviewed preview. Preview the run again.")
        current=ExecutionJob.objects.select_related("workflow","workspace").get(pk=job.pk)
        if current.state!="running" or current.lease_token!=job.lease_token or current.workflow.state!="published" or current.workflow.emergency_stopped or current.workspace.automation_emergency_stopped:
            raise RuntimeError("Execution stopped.")
        ExecutionJob.objects.filter(pk=job.pk,lease_token=job.lease_token,state="running").update(lease_until=timezone.now()+timedelta(minutes=10))
        reserve_usage(job.workspace_id, "connector", f"connector:{job.pk}:{change['key']}")
        receipt,created=StepReceipt.objects.get_or_create(job=job,step_key=change["key"])
        if not created:
            if receipt.state=="done": return unseal(receipt.result["ciphertext"])
            raise UncertainAction("Previous action outcome is unknown. Check the provider before restarting.")
        try: result=execute_action(job.workspace_id,change,job.pk)
        except ProviderError as exc:
            if exc.retry_after:
                receipt.delete();raise
            raise UncertainAction("Provider outcome is uncertain. Check the connection before restarting.") from exc
        except Exception as exc: raise UncertainAction("Provider outcome is uncertain. Check the connection before restarting.") from exc
        receipt.state="done";receipt.result={"ciphertext":seal(result)};receipt.save(update_fields=["state","result"]);return result
    def progress(logs):
        # Store only safe step metadata while a run is active. Provider results stay encrypted.
        safe = [{k: entry[k] for k in ("step", "type", "status") if k in entry} for entry in logs]
        if safe: safe[-1]["status"] = "running"
        ExecutionJob.objects.filter(pk=job.pk, lease_token=job.lease_token, state="running").update(
            output_data={"logs": safe}
        )
    result=evaluate(job.definition_snapshot.get("steps",[]),job.input_data,executor=dispatch,on_step=progress)
    with transaction.atomic():
        current=ExecutionJob.objects.select_for_update().get(pk=job.pk)
        if current.lease_token!=job.lease_token or current.state!="running": return
        current.output_data={"ciphertext":seal(result)} if job.planned_changes else result;current.state="succeeded" if result["state"]=="succeeded" else "failed"
        delay=next((x["retry_after"] for x in reversed(result["logs"]) if x.get("retry_after")),None)
        if delay and current.attempts<current.max_attempts:
            current.state="retrying";current.run_at=timezone.now()+timedelta(seconds=min(3600,delay*current.attempts))
        current.error="" if current.state=="succeeded" else next((x.get("error", "Workflow failed.") for x in reversed(result["logs"]) if x.get("status")=="failed"),"Workflow failed.")
        current.finished_at=None if current.state=="retrying" else timezone.now();current.lease_token="";current.lease_until=None;current.save()
