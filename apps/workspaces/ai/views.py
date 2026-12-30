from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.core.cache import cache
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.workspaces.models import AIReview, AIWorkspaceSettings, AIPromptTemplate, AuditEvent, KnowledgeDocument, Membership
from apps.workspaces.views import active_workspace, require_manager
from .forms import AISettingsForm, AIPromptTemplateForm, KnowledgeDocumentForm
from .service import approved_sources, generate
from apps.workspaces.models import GoogleDriveConnection

from django.db import transaction
from apps.workspaces.models import GoogleDriveFile
from .drive_api import SUPPORTED_MIME_TYPES


def _workspace(request):
    membership = active_workspace(request)
    if not membership:
        raise PermissionDenied
    return membership

@login_required
def home(request):
    member = _workspace(request); ws = member.workspace
    settings, _ = AIWorkspaceSettings.objects.get_or_create(workspace=ws)
    return render(request, "ai/home.html", {"current": member, "ai_settings": settings, "reviews": AIReview.objects.filter(workspace=ws)[:8], "documents": KnowledgeDocument.objects.filter(workspace=ws), "prompts": AIPromptTemplate.objects.filter(workspace=ws, enabled=True)})

@login_required
@require_http_methods(["GET", "POST"])
def settings_view(request):
    member = _workspace(request); require_manager(member)
    settings, _ = AIWorkspaceSettings.objects.get_or_create(workspace=member.workspace)
    form = AISettingsForm(request.POST or None, instance=settings)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False); obj.updated_by = request.user
        if obj.enabled and obj.provider == AIWorkspaceSettings.Provider.DISABLED:
            form.add_error("provider", "Choose a provider before enabling AI.")
        else:
            obj.save(); AuditEvent.objects.create(workspace=member.workspace, actor=request.user, action="ai.settings_updated", target=obj.provider, details={"model": obj.model, "sharing": obj.allow_external_processing, "review_required": obj.require_review})
            messages.success(request, "AI controls saved."); return redirect("ai_settings")
    return render(request, "ai/settings.html", {"current": member, "form": form})

@login_required
@require_http_methods(["GET", "POST"])
def knowledge(request):
    member = _workspace(request)
    require_manager(member)

    form = KnowledgeDocumentForm(
        request.POST or None,
        request.FILES or None,
    )

    if request.method == "POST" and form.is_valid():
        doc = form.save(commit=False)
        doc.workspace = member.workspace
        doc.uploaded_by = request.user

        upload = form.cleaned_data.get("attachment")

        if upload:
            doc.source_filename = upload.name[:255]

        doc.save()

        AuditEvent.objects.create(
            workspace=member.workspace,
            actor=request.user,
            action="ai.knowledge_added",
            target=doc.title,
            details={
                "approved": doc.approved_for_ai,
                "classification": doc.classification,
            },
        )

        messages.success(request, "Knowledge source saved.")
        return redirect("ai_knowledge")

    docs = KnowledgeDocument.objects.filter(
        workspace=member.workspace
    )

    drive_connection = GoogleDriveConnection.objects.filter(
        workspace=member.workspace
    ).values(
        "status",
        "account_email",
        "last_sync_at",
        "last_error",
    ).first()

    return render(
        request,
        "ai/knowledge.html",
        {
            "current": member,
            "form": form,
            "documents": docs,
            "drive_connection": drive_connection,
        },
    )

@login_required
@require_POST
def knowledge_approval(request, document_id):
    member = _workspace(request)
    require_manager(member)

    with transaction.atomic():

        doc = get_object_or_404(
            KnowledgeDocument,
            pk=document_id,
            workspace=member.workspace,
        )

        connection_id = GoogleDriveFile.objects.filter(
            knowledge_document_id=doc.pk
        ).values_list(
            "connection_id",
            flat=True,
        ).first()

        drive_file = None
        connection = None

        if connection_id:
            connection = (
                GoogleDriveConnection.objects
                .select_for_update()
                .filter(
                    pk=connection_id,
                    workspace_id=member.workspace_id,
                )
                .first()
            )

            if not connection:
                messages.error(
                    request,
                    "Invalid Drive source.",
                )

                return redirect("ai_knowledge")

            drive_file = GoogleDriveFile.objects.filter(
                connection=connection,
                knowledge_document_id=doc.pk,
            ).first()

            if not drive_file:
                messages.error(
                    request,
                    "Drive source is unavailable.",
                )

                return redirect("ai_knowledge")

        doc = get_object_or_404(
            KnowledgeDocument.objects.select_for_update(),
            pk=document_id,
            workspace=member.workspace,
        )

        if not doc.approved_for_ai and drive_file:
            if (
                connection.status
                != GoogleDriveConnection.Status.CONNECTED

                or drive_file.status
                != GoogleDriveFile.Status.SYNCED

                or drive_file.mime_type
                not in SUPPORTED_MIME_TYPES
            ):
                messages.error(
                    request,
                    "Sync this Drive document successfully "
                    "before approving it for AI.",
                )

                return redirect("ai_knowledge")

        doc.approved_for_ai = not doc.approved_for_ai

        doc.save(
            update_fields=["approved_for_ai"]
        )

        AuditEvent.objects.create(
            workspace=member.workspace,
            actor=request.user,
            action="ai.knowledge_approval_changed",
            target=doc.title,
            details={
                "approved": doc.approved_for_ai,
            },
        )

    messages.success(
        request,
        "AI source approval updated.",
    )

    return redirect("ai_knowledge")
@login_required
@require_http_methods(["GET", "POST"])
def prompts(request):
    member = _workspace(request); require_manager(member)
    form = AIPromptTemplateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        prompt = form.save(commit=False); prompt.workspace = member.workspace; prompt.created_by = request.user; prompt.save()
        AuditEvent.objects.create(workspace=member.workspace, actor=request.user, action="ai.prompt_created", target=prompt.title)
        messages.success(request, "Reusable prompt saved."); return redirect("ai_prompts")
    return render(request, "ai/prompts.html", {"current": member, "form": form, "prompts": AIPromptTemplate.objects.filter(workspace=member.workspace)})

@login_required
@require_http_methods(["GET", "POST"])
def ask(request):
    member = _workspace(request); ws = member.workspace
    settings = AIWorkspaceSettings.objects.filter(workspace=ws).first()
    if request.method == "GET":
        return render(request, "ai/ask.html", {"current": member, "prompts": AIPromptTemplate.objects.filter(workspace=ws, enabled=True)})
    question = request.POST.get("question", "").strip()[:6000]
    purpose = request.POST.get("purpose", "question")
    if purpose not in {"question", "summary", "sop", "checklist", "workflow", "explain"}: purpose = "question"
    if len(question) < 5:
        messages.error(request, "Enter a little more detail for the AI draft."); return redirect("ai_ask")
    key = f"ai-rate:{ws.pk}:{request.user.pk}"
    count = cache.get(key, 0)
    if count >= 12:
        messages.error(request, "AI request limit reached. Please wait a minute."); return redirect("ai_ask")
    cache.set(key, count + 1, 60)
    if not settings or not settings.enabled or not settings.allow_external_processing:
        messages.error(request, "AI is disabled or external processing has not been approved by a workspace admin."); return redirect("ai_ask")
    sources = approved_sources(ws, question)
    try:
        from apps.control.usage import reserve_usage, record_ai_cost
        usage_key = reserve_usage(ws.pk, "ai")
        answer = generate(model=settings.model, instructions=settings.system_instructions, question=question, sources=sources, purpose=purpose,
                          usage_callback=lambda usage: record_ai_cost(ws.pk, usage_key, usage, settings.model))
    except (ImproperlyConfigured, RuntimeError, ValueError) as exc:
        messages.error(request, str(exc)); return redirect("ai_ask")
    review = AIReview.objects.create(workspace=ws, created_by=request.user, purpose=purpose, title=question[:180], content=answer, sources=[{k: s[k] for k in ("kind", "id", "title", "url")} for s in sources], model=settings.model)
    AuditEvent.objects.create(workspace=ws, actor=request.user, action="ai.draft_created", target=f"review:{review.pk}", details={"purpose": purpose, "model": settings.model, "source_count": len(sources), "sources": review.sources, "review_required": settings.require_review})
    messages.success(request, "AI draft saved for human review. It has not changed any business system.")
    return redirect("ai_review_detail", review_id=review.pk)

@login_required
def review_list(request):
    member = _workspace(request)
    return render(request, "ai/reviews.html", {"current": member, "reviews": AIReview.objects.filter(workspace=member.workspace).select_related("created_by", "reviewed_by")})

@login_required
@require_http_methods(["GET", "POST"])
def review_detail(request, review_id):
    member = _workspace(request); review = get_object_or_404(AIReview, pk=review_id, workspace=member.workspace)
    if request.method == "POST":
        require_manager(member)
        if review.state != AIReview.State.PENDING:
            messages.error(request, "This draft was already reviewed."); return redirect("ai_reviews")
        action = request.POST.get("action")
        if action not in {"approve", "reject"}: return redirect("ai_review_detail", review_id=review.pk)
        review.content = request.POST.get("content", review.content)[:20000]
        review.review_note = request.POST.get("review_note", "")[:1000]
        review.state = AIReview.State.APPROVED if action == "approve" else AIReview.State.REJECTED
        review.reviewed_by = request.user; review.reviewed_at = timezone.now(); review.save()
        AuditEvent.objects.create(workspace=member.workspace, actor=request.user, action=f"ai.draft_{action}d", target=f"review:{review.pk}", details={"state": review.state})
        messages.success(request, "Draft review recorded. No outside action was performed."); return redirect("ai_review_detail", review_id=review.pk)
    return render(request, "ai/review_detail.html", {"current": member, "review": review})
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from apps.workspaces.models import AuditEvent, ProcessDocument
from apps.workspaces.views import active_workspace, require_manager

@login_required
@require_POST
def process_document_approval(request, document_id):
    member = active_workspace(request); require_manager(member)
    doc = get_object_or_404(ProcessDocument, pk=document_id, process__workspace=member.workspace)
    doc.approved_for_ai = not doc.approved_for_ai
    doc.save(update_fields=["approved_for_ai"])
    AuditEvent.objects.create(workspace=member.workspace, actor=request.user, action="ai.process_document_approval_changed", target=doc.title, details={"approved": doc.approved_for_ai})
    messages.success(request, "AI source approval updated.")
    return redirect("process_detail", process_id=doc.process_id)

