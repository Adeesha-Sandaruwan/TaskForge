from django.core.management.base import BaseCommand
from apps.workspaces.models import Workspace
from apps.automations.governance import refresh_expiry

class Command(BaseCommand):
    help="Expire overdue approvals and open backup review when a step is overdue."
    def handle(self,*args,**options):
        for workspace in Workspace.objects.iterator(): refresh_expiry(workspace)
        self.stdout.write("Approval deadlines processed.")
