import calendar
from datetime import datetime, timedelta, timezone as utc
from zoneinfo import ZoneInfo
from django.db import transaction
from django.utils import timezone
from apps.automations.engine import evaluate
from apps.automations.models import ExecutionJob
from apps.workspaces.models import Membership
from .models import Schedule
from .schedule_review import planned_actions, plan_hash


def next_slot(rule, after):
    zone = ZoneInfo(rule.timezone_name)
    local = after.astimezone(zone)
    for offset in range(370):
        day = local.date() + timedelta(days=offset)
        if rule.frequency == "weekly" and day.weekday() != rule.weekday: continue
        if rule.frequency == "monthly" and day.day != min(rule.monthday, calendar.monthrange(day.year, day.month)[1]): continue
        naive = datetime.combine(day, rule.local_time)
        # Move forward through a daylight-saving gap. Use the first occurrence of a repeated time.
        for minute in range(181):
            candidate = (naive + timedelta(minutes=minute)).replace(tzinfo=zone, fold=0)
            instant = candidate.astimezone(utc.utc)
            if instant.astimezone(zone).replace(tzinfo=None) == candidate.replace(tzinfo=None):
                if instant > after: return instant
                break
    raise ValueError("No next occurrence could be calculated.")


def queue_due_schedules():
    now = timezone.now()
    ids = list(Schedule.objects.filter(enabled=True, next_run__lte=now).values_list("pk", flat=True))
    for pk in ids:
        with transaction.atomic():
            rule = Schedule.objects.select_for_update().select_related("release__workflow", "release__environment", "workspace").filter(pk=pk, enabled=True, next_run__lte=now).first()
            if not rule: continue
            release = rule.release
            workflow = release.workflow
            error = ""
            if not Membership.objects.filter(workspace=rule.workspace, user=rule.owner, role__in=["owner","admin"]).exists():
                error = "Schedule owner no longer has management access."
            elif release.environment.workspace_id != rule.workspace_id or workflow.workspace_id != rule.workspace_id:
                error = "Release belongs to another workspace."
            elif not release.environment.enabled or release.state != "active" or workflow.state != "published":
                error = "The release or workflow is no longer active."
            elif workflow.emergency_stopped or rule.workspace.automation_emergency_stopped:
                error = "Execution is stopped."
            elif release.risk not in ("low","medium") or workflow.risk not in ("low","medium"):
                error = "High-risk workflows require individual approval."
            else:
                try:
                    changes = planned_actions(release, rule.payload, rule.workspace)
                    if changes and (not rule.approved_by_id or rule.approved_hash != plan_hash(rule, changes)
                                    or not Membership.objects.filter(workspace=rule.workspace, user_id=rule.approved_by_id,
                                        role__in=["owner","admin"]).exists()):
                        error = "Scheduled external actions need independent review."
                except ValueError as exc: error = str(exc)
            if error:
                rule.enabled = False
                rule.last_error = error
            else:
                slot = rule.next_run
                ExecutionJob.objects.get_or_create(
                    idempotency_key=f"schedule:{rule.pk}:{slot.isoformat()}",
                    defaults={"workspace":rule.workspace, "workflow":workflow, "requested_by":rule.owner,
                              "input_data":rule.payload, "definition_snapshot":release.definition,
                              "version_number":release.source_version, "planned_changes":changes, "run_at":now},
                )
                rule.last_run = slot
                rule.next_run = next_slot(rule, now)
                rule.last_error = ""
            rule.save()

