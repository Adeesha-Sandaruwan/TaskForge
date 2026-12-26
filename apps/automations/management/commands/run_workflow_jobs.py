from django.core.management.base import BaseCommand
from apps.automations.jobs import claim_job, run_job

class Command(BaseCommand):
    help = "Process due workflow jobs. Schedule this command regularly or run it under a supervisor."
    def handle(self, *args, **options):
        while job := claim_job():
            run_job(job)
            self.stdout.write(f"Job {job.pk} processed")
