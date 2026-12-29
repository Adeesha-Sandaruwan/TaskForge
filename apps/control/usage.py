from uuid import uuid4
from decimal import Decimal, InvalidOperation
from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from apps.workspaces.models import Workspace
from .models import UsageEvent, UsageLimit


def month_start():
    return timezone.now().replace(day=1,hour=0,minute=0,second=0,microsecond=0)


@transaction.atomic
def reserve_usage(workspace_id, kind, key=None):
    Workspace.objects.select_for_update().get(pk=workspace_id)
    key=key or str(uuid4())
    if UsageEvent.objects.filter(workspace_id=workspace_id,event_key=key).exists(): return key
    limit=UsageLimit.objects.filter(workspace_id=workspace_id,kind=kind).first()
    used=UsageEvent.objects.filter(workspace_id=workspace_id,kind=kind,created_at__gte=month_start()).aggregate(n=Sum("units"))["n"] or 0
    if limit and used>=limit.monthly_limit: raise ValueError("Workspace monthly usage limit reached.")
    UsageEvent.objects.create(workspace_id=workspace_id,kind=kind,event_key=key)
    return key


def record_ai_cost(workspace_id, key, usage, model):
    rates = getattr(settings, "AI_MODEL_PRICES", {}).get(model)
    if not rates: return
    try:
        incoming, outgoing = Decimal(str(rates["input"])), Decimal(str(rates["output"]))
        tokens_in, tokens_out = int(usage["input_tokens"]), int(usage["output_tokens"])
        if min(incoming, outgoing, tokens_in, tokens_out) < 0: return
        cost = (incoming * tokens_in + outgoing * tokens_out) / Decimal(1000000)
        UsageEvent.objects.filter(workspace_id=workspace_id,event_key=key).update(cost=cost.quantize(Decimal("0.0001")))
    except (KeyError, TypeError, ValueError, InvalidOperation): return

