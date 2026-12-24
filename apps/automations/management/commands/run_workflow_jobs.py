from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.automations.engine import evaluate
from apps.automations.models import ExecutionJob

class Command(BaseCommand):
    help="Process due workflow jobs. External provider actions remain simulated until adapters are installed."
    def handle(self,*args,**options):
        while True:
            with transaction.atomic():
                job=ExecutionJob.objects.select_for_update(skip_locked=True).filter(state__in=["queued","retrying"],run_at__lte=timezone.now(),workflow__state="published",workflow__emergency_stopped=False,workspace__automation_emergency_stopped=False).order_by("run_at").first()
                if not job: break
                job.state="running";job.attempts+=1;job.started_at=timezone.now();job.save(update_fields=["state","attempts","started_at"])
            try:
                result=evaluate(job.workflow.definition.get("steps",[]),job.input_data)
                job.output_data=result;job.state="succeeded" if result["state"]=="succeeded" else "failed";job.error="" if job.state=="succeeded" else str(result["logs"][-1].get("error","Workflow step failed"))
            except Exception as exc:
                job.error=str(exc)[:3000];job.state="retrying" if job.attempts<job.max_attempts else "failed";job.run_at=timezone.now()+timezone.timedelta(seconds=30*job.attempts)
            if job.state not in {"retrying"}: job.finished_at=timezone.now()
            job.save();self.stdout.write(f"{job.pk}: {job.state}")
