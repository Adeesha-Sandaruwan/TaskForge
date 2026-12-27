import hashlib
import hmac
import json
import re
import time
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import WebhookSubscription,WebhookDelivery,Connector
from .secrets import unseal
from .engine import evaluate
from .providers import validate_action
from .governance import create_request,event

@csrf_exempt
@require_POST
def receive(request,subscription_id):
    if int(request.META.get("CONTENT_LENGTH") or 0)>65536: return JsonResponse({"error":"Payload too large."},status=413)
    sub=WebhookSubscription.objects.select_related("workflow__workspace","workflow__owner").filter(pk=subscription_id,active=True).first()
    if not sub: return JsonResponse({"error":"Unknown subscription."},status=404)
    stamp=request.headers.get("X-TaskForge-Timestamp","");eid=request.headers.get("X-TaskForge-Event-ID","");signature=request.headers.get("X-TaskForge-Signature","")
    if not stamp.isdigit() or abs(time.time()-int(stamp))>300 or not re.fullmatch(r"[A-Za-z0-9_-]{1,120}",eid): return JsonResponse({"error":"Invalid signature headers."},status=401)
    raw=request.body
    if len(raw)>65536: return JsonResponse({"error":"Payload too large."},status=413)
    secret=unseal(sub.secret_ciphertext)["secret"]
    expected=hmac.new(secret.encode(),stamp.encode()+b"."+eid.encode()+b"."+raw,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,signature): return JsonResponse({"error":"Invalid signature."},status=401)
    w=sub.workflow
    if w.state!="published" or w.emergency_stopped or w.workspace.automation_emergency_stopped: return JsonResponse({"error":"Workflow is stopped."},status=409)
    try:
        payload=json.loads(raw)
        if not isinstance(payload,dict): raise ValueError("Input must be an object.")
        result=evaluate(w.definition.get("steps",[]),payload)
        if result["state"]!="succeeded": raise ValueError("Workflow preview failed.")
        for change in result["changes"]:
            c=Connector.objects.get(pk=change["connector_id"],workspace=w.workspace,status="connected")
            validate_action(c,change["operation"],change["input"])
        with transaction.atomic():
            delivery,created=WebhookDelivery.objects.get_or_create(subscription=sub,event_id=eid)
            if not created: return JsonResponse({"status":"duplicate"},status=200)
            approval=create_request(w,w.owner,"run",payload,result["changes"],{"request_key":hashlib.sha256(f"webhook:{sub.pk}:{eid}".encode()).hexdigest()})
            delivery.approval=approval;delivery.save(update_fields=["approval"])
            event(w.workspace,None,"webhook.received",approval,subscription_id=sub.pk,event_id=eid)
    except (ValueError,ValidationError,Connector.DoesNotExist,TypeError): return JsonResponse({"error":"Payload or approval routing is invalid."},status=400)
    return JsonResponse({"status":"awaiting_approval"},status=202)
