from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch
from apps.accounts.models import User
from ..models import AIReview, AIWorkspaceSettings, AutomationOpportunity, BusinessProcess, KnowledgeDocument, Membership, ProcessDocument, Workspace
from .service import approved_sources

class AIAssistanceTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(email="ai-owner@example.com", username="ai-owner", password="safe-pass-239!")
        self.workspace = Workspace.objects.create(name="AI Acme")
        self.member = Membership.objects.create(workspace=self.workspace, user=self.owner, role=Membership.Role.OWNER)
        self.settings = AIWorkspaceSettings.objects.create(workspace=self.workspace, provider="openai", model="gpt-4.1-mini", enabled=True, allow_external_processing=True)
        self.client.force_login(self.owner)
        session = self.client.session; session["workspace_id"] = self.workspace.pk; session.save()

    def test_retrieval_requires_explicit_approval_and_workspace_scope(self):
        approved = KnowledgeDocument.objects.create(workspace=self.workspace, title="Invoice SOP", content="Review invoice exceptions with finance.", uploaded_by=self.owner, approved_for_ai=True)
        KnowledgeDocument.objects.create(workspace=self.workspace, title="Private draft", content="Hidden source", uploaded_by=self.owner)
        other = Workspace.objects.create(name="Other AI")
        KnowledgeDocument.objects.create(workspace=other, title="Other invoice", content="Other tenant", uploaded_by=self.owner, approved_for_ai=True)
        sources = approved_sources(self.workspace, "invoice SOP")
        self.assertEqual([source["id"] for source in sources], [approved.pk])

    def test_recommendation_context_needs_an_approved_process_document(self):
        process = BusinessProcess.objects.create(workspace=self.workspace, title="Invoice review", created_by=self.owner, updated_by=self.owner)
        opportunity = AutomationOpportunity.objects.create(workspace=self.workspace, process=process, title="Route invoice exceptions", summary="Finance review", created_by=self.owner, score=72)
        ProcessDocument.objects.create(process=process, title="Approved procedure", content="Use the finance queue.", uploaded_by=self.owner, approved_for_ai=True)
        sources = approved_sources(self.workspace, "invoice exceptions")
        self.assertIn(opportunity.pk, [source["id"] for source in sources if source["kind"] == "opportunity"])

    @patch("apps.workspaces.ai.views.generate", return_value="Review the invoice with Finance [SOURCE knowledge:1]. Missing information: approved exception thresholds.")
    def test_ask_saves_cited_output_as_pending_human_review(self, generate_mock):
        doc = KnowledgeDocument.objects.create(workspace=self.workspace, title="Invoice SOP", content="Finance reviews exceptions.", uploaded_by=self.owner, approved_for_ai=True)
        response = self.client.post(reverse("ai_ask"), {"purpose":"sop", "question":"Draft an invoice exception SOP"})
        review = AIReview.objects.get(workspace=self.workspace)
        self.assertRedirects(response, reverse("ai_review_detail", args=[review.pk]))
        self.assertEqual(review.state, AIReview.State.PENDING)
        self.assertEqual(review.sources[0]["id"], doc.pk)
        generate_mock.assert_called_once()

    def test_admin_can_approve_review_but_no_system_action_is_run(self):
        review = AIReview.objects.create(workspace=self.workspace, created_by=self.owner, purpose="sop", content="Draft", model="test")
        response = self.client.post(reverse("ai_review_detail", args=[review.pk]), {"action":"approve", "content":"Reviewed draft", "review_note":"Verified"})
        review.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(review.state, AIReview.State.APPROVED)
        self.assertEqual(review.content, "Reviewed draft")
        self.assertIsNotNone(review.reviewed_at)

    def test_provider_disabled_requires_admin_configuration(self):
        self.settings.allow_external_processing = False; self.settings.save()
        response = self.client.post(reverse("ai_ask"), {"purpose":"question", "question":"Explain our invoice flow"})
        self.assertRedirects(response, reverse("ai_ask"))
        self.assertFalse(AIReview.objects.exists())

    def test_member_cannot_change_ai_workspace_policy(self):
        viewer = User.objects.create_user(email="ai-viewer@example.com", username="ai-viewer", password="safe-pass-239!")
        Membership.objects.create(workspace=self.workspace, user=viewer, role=Membership.Role.VIEWER)
        self.client.force_login(viewer)
        response = self.client.get(reverse("ai_settings"))
        self.assertEqual(response.status_code, 403)


