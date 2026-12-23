from .models import ApprovalPolicy

def required_policy(workflow, amount=None):
    qs=ApprovalPolicy.objects.filter(workspace=workflow.workspace,active=True).filter(risk_level__in=[workflow.risk,"medium"])
    if amount is not None: qs=qs.filter(amount_threshold__isnull=True) | qs.filter(amount_threshold__lte=amount)
    return qs.order_by("-approval_count","-expiry_hours").first()
