import re
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from apps.operations.models import Notification
from apps.workspaces.models import BusinessProcess, ProcessVersion
from apps.workspaces.process_views import process_snapshot
from .models import RetentionPolicy, ReportRun
from .releases import audit, manager


def duplicate_processes(workspace):
    groups={}
    for process in BusinessProcess.objects.filter(workspace=workspace).exclude(lifecycle="archived").only("id","title"):
        key=re.sub(r"[^a-z0-9]+","",process.title.casefold())
        if key: groups.setdefault(key,[]).append(process)
    return [items for items in groups.values() if len(items)>1]


@transaction.atomic
def archive_processes(workspace,user,ids):
    manager(workspace,user)
    for p in BusinessProcess.objects.select_for_update().filter(workspace=workspace,pk__in=ids).exclude(lifecycle="archived"):
        p.lifecycle="archived";p.current_version+=1;p.updated_by=user;p.save()
        ProcessVersion.objects.create(process=p,version=p.current_version,editor=user,
                                      snapshot=process_snapshot(p),change_note="Bulk archive")
        audit(workspace,user,"process.archived",p.title)


def apply_retention():
    now=timezone.now()
    for policy in RetentionPolicy.objects.filter(enabled=True):
        # Never remove queued or in-flight email, audit records, releases or workflow receipts.
        Notification.objects.filter(workspace=policy.workspace,created_at__lt=now-timedelta(days=max(30,policy.notification_days)),
                                    email_state__in=["sent","skipped","failed"]).delete()
        ReportRun.objects.filter(schedule__workspace=policy.workspace,
                                 created_at__lt=now-timedelta(days=max(30,policy.report_days))).delete()

