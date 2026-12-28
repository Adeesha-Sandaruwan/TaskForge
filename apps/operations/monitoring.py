from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone
from apps.automations.secrets import unseal


def explain_error(error):
    text = (error or "").lower()
    if "rate limit" in text: return "The provider is busy. Wait before trying again."
    if "uncertain" in text or "may have completed" in text: return "Check the provider record before taking further action."
    if "permission" in text or "sign-in" in text: return "Check the connection permissions or reconnect the account."
    if "required" in text or "missing" in text: return "Check the required input fields."
    if "stopped" in text: return "Execution was stopped by a safety control."
    if "timeout" in text: return "A step timed out. Check the input and provider availability."
    return "A step failed. Check the workflow configuration and input."


def job_timeline(job):
    data = job.output_data or {}
    if "ciphertext" in data:
        try: data = unseal(data["ciphertext"])
        except ImproperlyConfigured: data = {}
    logs = []
    for entry in data.get("logs", []):
        logs.append({
            "step": str(entry.get("step", "Step"))[:160],
            "type": str(entry.get("type", ""))[:30],
            "status": entry.get("status", "unknown"),
            "explanation": explain_error(entry.get("error")) if entry.get("status") == "failed" else "",
        })
    return logs


def retry_block_reason(job):
    if job.state != "failed": return "Only failed runs can be retried."
    if job.workflow.state != "published" or job.workflow.emergency_stopped or job.workspace.automation_emergency_stopped:
        return "The workflow must be published and running."
    if job.version_number != job.workflow.current_version:
        return "The workflow version changed. Preview a new run."
    if job.receipts.filter(state="started").exists():
        return "Check the provider outcome before retrying."
    if job.attempts >= 10: return "This run has reached the retry limit."
    return ""


def retry_job(job):
    from django.db import transaction
    from apps.automations.models import ExecutionJob
    with transaction.atomic():
        locked = ExecutionJob.objects.select_for_update().select_related("workflow", "workspace").get(pk=job.pk)
        reason = retry_block_reason(locked)
        if reason: raise ValueError(reason)
        locked.state = "queued"
        locked.max_attempts = max(locked.max_attempts, locked.attempts + 1)
        locked.run_at = timezone.now()
        locked.finished_at = None
        locked.error = ""
        locked.lease_token = ""
        locked.lease_until = None
        locked.save()
    return locked

