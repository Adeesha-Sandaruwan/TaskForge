import signal
import time
from django.core.management.base import BaseCommand
from apps.workspaces.models import Workspace
from apps.automations.governance import refresh_expiry
from apps.automations.jobs import claim_job,run_job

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
        while not stopping:
            for workspace in Workspace.objects.iterator(): refresh_expiry(workspace)
            job=claim_job()
            if job: run_job(job)
            else:
                for _ in range(interval):
                    if stopping: break
                    time.sleep(1)
