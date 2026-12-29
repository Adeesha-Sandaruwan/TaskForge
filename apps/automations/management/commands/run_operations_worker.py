import signal
import time
import logging
from django.core.management.base import BaseCommand
from apps.workspaces.models import Workspace
from apps.automations.governance import refresh_expiry
from apps.automations.jobs import claim_job,run_job
from apps.operations.alert_scan import scan_alerts
from apps.operations.email_delivery import deliver_one
from apps.control.scheduling import queue_due_schedules
from apps.control.reporting import run_due_reports
from apps.control.incidents import scan_incidents
from apps.control.governance import apply_retention

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help="Run workflow jobs and approval deadlines continuously."
    def add_arguments(self,parser): parser.add_argument("--interval",type=int,default=5)
    def handle(self,*args,**options):
        stopping=False
        def stop(*_):
            nonlocal stopping
            stopping=True
        signal.signal(signal.SIGTERM,stop)
        if hasattr(signal,"SIGINT"): signal.signal(signal.SIGINT,stop)
        interval=max(1,min(options["interval"],60))
        next_scan = 0
        next_retention = 0
        while not stopping:
            if time.monotonic() >= next_scan:
                def expiry():
                    for workspace in Workspace.objects.iterator(): refresh_expiry(workspace)
                def emails():
                    for _ in range(100):
                        if stopping or not deliver_one(): break
                tasks = [expiry, queue_due_schedules, run_due_reports, scan_incidents, scan_alerts, emails]
                if time.monotonic() >= next_retention:
                    tasks.append(apply_retention)
                    next_retention = time.monotonic() + 86400
                for task in tasks:
                    try: task()
                    except Exception: logger.exception("Operations task %s failed", task.__name__)
                next_scan = time.monotonic() + 30
            job=claim_job()
            if job:
                try:
                    run_job(job)
                except Exception:
                    # The lease will expire and the recovery path will inspect any receipts.
                    logger.exception("Workflow job %s stopped unexpectedly", job.pk)
            else:
                for _ in range(interval):
                    if stopping: break
                    time.sleep(1)
