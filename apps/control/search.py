from django.db.models import Q
from django.urls import reverse
from apps.workspaces.models import BusinessProcess, KnowledgeDocument, ProcessDocument, AutomationOpportunity
from apps.automations.models import Workflow, Approval


def search_workspace(workspace, query, can_manage=False):
    q = query.strip()[:100]
    if len(q) < 2: return []
    sources = [
        ("Processes", BusinessProcess.objects.filter(workspace=workspace).filter(Q(title__icontains=q)|Q(team__icontains=q)|Q(purpose__icontains=q)), "title", "process_detail"),
        ("Workflows", Workflow.objects.filter(workspace=workspace, name__icontains=q), "name", "workflow_detail"),
        ("Knowledge", KnowledgeDocument.objects.filter(workspace=workspace, title__icontains=q), "title", None),
        ("Process documents", ProcessDocument.objects.filter(process__workspace=workspace, title__icontains=q), "title", "process_detail"),
        ("Opportunities", AutomationOpportunity.objects.filter(workspace=workspace, title__icontains=q), "title", "opportunity_detail"),
        ("Approvals", Approval.objects.filter(workspace=workspace).filter(Q(reason__icontains=q)|Q(workflow__name__icontains=q)), "reason", "approval_inbox"),
    ]
    if not can_manage:
        sources = [source for source in sources if source[0] != "Knowledge"]
    results = []
    for label, qs, field, route in sources:
        items = []
        for item in qs.order_by("pk")[:20]:
            if label == "Process documents": url = reverse(route, args=[item.process_id])
            elif label == "Knowledge": url = reverse("ai_knowledge") + f"#knowledge-{item.pk}"
            elif label == "Approvals": url = reverse(route)
            else: url = reverse(route, args=[item.pk])
            items.append({"title":getattr(item,field), "url":url})
        if items: results.append({"label":label, "items":items})
    return results

