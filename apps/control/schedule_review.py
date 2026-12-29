import hashlib
import json
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from django.db import transaction
from apps.automations.engine import evaluate
from apps.automations.models import Connector
from apps.automations.providers import validate_action
from .releases import audit, manager


def planned_actions(release, payload, workspace):
    if not isinstance(payload, dict):
        raise ValueError("Enter a JSON object.")
    result = evaluate(release.definition.get("steps", []), payload)
    if result["state"] != "succeeded":
        raise ValueError("The sample input does not pass workflow validation.")
    for change in result["changes"]:
        connector = Connector.objects.filter(pk=change.get("connector_id"), workspace=workspace,
                                             status="connected", emergency_stopped=False).first()
        if not connector:
            raise ValueError("A planned connection is unavailable.")
        validate_action(connector, change["operation"], change["input"])
    return result["changes"]


def plan_hash(rule, changes):
    data = {"schedule":rule.pk, "owner":rule.owner_id, "release":rule.release_id,
            "definition":rule.release.definition, "payload":rule.payload, "changes":changes,
            "frequency":rule.frequency, "time":str(rule.local_time), "weekday":rule.weekday,
            "monthday":rule.monthday, "timezone":rule.timezone_name}
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@transaction.atomic
def review_schedule(rule, user, expected_hash):
    from .models import Schedule
    rule = Schedule.objects.select_for_update().select_related("release", "workspace").get(pk=rule.pk)
    manager(rule.workspace, user)
    if rule.owner_id == user.pk:
        raise PermissionDenied("An independent manager must review scheduled actions.")
    release = rule.release
    if (release.state != "active" or not release.environment.enabled or release.risk not in ("low","medium")
            or release.workflow.state != "published" or release.workflow.emergency_stopped
            or rule.workspace.automation_emergency_stopped):
        raise ValidationError("Choose an active low or medium risk release.")
    changes = planned_actions(release, rule.payload, rule.workspace)
    digest = plan_hash(rule, changes)
    if digest != expected_hash:
        raise ValidationError("The schedule changed. Review the current plan again.")
    rule.approved_hash = digest
    rule.approved_by = user
    rule.approved_at = timezone.now()
    rule.save(update_fields=["approved_hash","approved_by","approved_at"])
    audit(rule.workspace, user, "schedule.actions_approved", rule.name)
