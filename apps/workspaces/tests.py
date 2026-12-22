from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from apps.accounts.models import User
from .models import Invitation, Membership, Workspace

class WorkspaceFlowsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(email="owner@example.com", username="owner", password="safe-pass-239!", first_name="Owner")
        self.workspace = Workspace.objects.create(name="Acme", industry="Retail")
        Membership.objects.create(workspace=self.workspace, user=self.owner, role=Membership.Role.OWNER)
        self.client.force_login(self.owner)
        session = self.client.session
        session["workspace_id"] = self.workspace.pk
        session.save()

    def test_owner_can_update_business_profile(self):
        response = self.client.post(reverse("workspace_profile"), {"name":"Acme Ltd", "industry":"Retail", "company_size":"small", "regions":"Sri Lanka", "working_hours":"Weekdays", "timezone":"Asia/Colombo", "brand_color":"#123abc", "languages":["en","si"], "business_goals":"Reduce manual work"})
        self.assertRedirects(response, reverse("workspace_profile"))
        self.workspace.refresh_from_db()
        self.assertEqual(self.workspace.name, "Acme Ltd")
        self.assertTrue(self.workspace.onboarding_complete)

    def test_owner_can_create_role_scoped_invitation(self):
        response = self.client.post(reverse("workspace_invite"), {"email":"new@example.com", "role":"viewer"})
        self.assertEqual(response.status_code, 200)
        invitation = Invitation.objects.get(email="new@example.com")
        self.assertEqual(invitation.role, Membership.Role.VIEWER)

    def test_csv_import_is_validated_and_saved_in_workspace(self):
        upload = SimpleUploadedFile("processes.csv", b"process,owner\nClose books,Finance\n", content_type="text/csv")
        response = self.client.post(reverse("workspace_import"), {"file": upload})
        self.assertEqual(response.status_code, 200)
        from .models import ImportBatch
        batch = ImportBatch.objects.get(workspace=self.workspace)
        self.assertEqual(batch.valid_count, 1)
        self.assertEqual(batch.records[0]["process"], "Close books")

    def test_member_cannot_edit_workspace_profile(self):
        viewer = User.objects.create_user(email="viewer@example.com", username="viewer", password="safe-pass-239!")
        Membership.objects.create(workspace=self.workspace, user=viewer, role=Membership.Role.VIEWER)
        self.client.force_login(viewer)
        response = self.client.get(reverse("workspace_profile"))
        self.assertEqual(response.status_code, 403)

    def test_member_can_only_switch_into_own_workspace(self):
        other = Workspace.objects.create(name="Other")
        response = self.client.post(reverse("workspace_switch", args=[other.pk]))
        self.assertEqual(response.status_code, 404)

    def test_dashboard_renders_for_workspace_owner(self):
        response = self.client.get(reverse("workspace_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Good to see you")
        self.assertContains(response, "tour-box[hidden]")

    def test_profile_and_import_screens_render(self):
        profile = self.client.get(reverse("workspace_profile"))
        self.assertEqual(profile.status_code, 200)
        self.assertNotContains(profile, 'id="tour"')
        self.assertEqual(self.client.get(reverse("workspace_import")).status_code, 200)

    def test_process_create_versions_and_opportunity_estimate(self):
        data = {
            "title": "Reconcile invoices", "purpose": "Match supplier bills", "team": "Finance",
            "owner": str(self.owner.pk), "lifecycle": "active", "risk": "low",
            "data_classification": "internal", "automation_state": "unknown",
            "weekly_volume": "200", "cycle_minutes": "20", "manual_minutes": "12",
            "hourly_cost": "50", "error_rate": "2", "exception_rate": "3",
            "approval_wait_minutes": "60", "manual_entry_percent": "70",
            "systems_text": "ERP, Email", "inputs_text": "Invoice", "outputs_text": "Matched bill",
            "handoffs_text": "Finance lead", "policies_text": "FIN-01",
            "steps_json": '[{"name":"Read invoice","owner":"Finance","tool":"ERP"}]',
            "diagram_source": "A --> B", "change_note": "Initial map",
        }
        response = self.client.post(reverse("process_create"), data)
        self.assertEqual(response.status_code, 302)
        from .models import AutomationOpportunity, BusinessProcess, ProcessVersion
        process = BusinessProcess.objects.get(title="Reconcile invoices")
        self.assertEqual(process.current_version, 1)
        self.assertEqual(process.systems, ["ERP", "Email"])
        self.assertEqual(ProcessVersion.objects.filter(process=process).count(), 1)
        response = self.client.post(reverse("assess_process", args=[process.pk]))
        opportunity = AutomationOpportunity.objects.get(process=process)
        self.assertEqual(response.status_code, 302)
        self.assertGreater(opportunity.score, 0)
        self.assertGreater(opportunity.estimated_hours_saved_year, 0)
        self.assertIn("score_weights", opportunity.assumptions)

    def test_process_and_opportunity_are_workspace_scoped(self):
        from .models import BusinessProcess
        process = BusinessProcess.objects.create(workspace=self.workspace, title="Secure flow", created_by=self.owner, updated_by=self.owner)
        other_workspace = Workspace.objects.create(name="Separate")
        other_user = User.objects.create_user(email="other@example.com", username="other", password="safe-pass-239!")
        Membership.objects.create(workspace=other_workspace, user=other_user, role=Membership.Role.OWNER)
        self.client.force_login(other_user)
        response = self.client.get(reverse("process_detail", args=[process.pk]))
        self.assertEqual(response.status_code, 404)

    def test_process_map_and_opportunity_pages_render(self):
        from .models import BusinessProcess
        process = BusinessProcess.objects.create(workspace=self.workspace, title="Invoice flow", created_by=self.owner, updated_by=self.owner, steps=[{"name":"Review","owner":"Finance"}])
        self.assertEqual(self.client.get(reverse("process_list")).status_code, 200)
        detail = self.client.get(reverse("process_detail", args=[process.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "CURRENT-STATE MAP")
        self.assertEqual(self.client.get(reverse("opportunity_list")).status_code, 200)

    def test_opportunity_actions_edit_recalculate_and_measure(self):
        from .models import AutomationOpportunity, BusinessProcess
        process = BusinessProcess.objects.create(workspace=self.workspace, title="Weekly review", created_by=self.owner, updated_by=self.owner, weekly_volume=100, manual_minutes=10, hourly_cost=40)
        opportunity = AutomationOpportunity.objects.create(workspace=self.workspace, process=process, title="Automate weekly review", created_by=self.owner, estimated_hours_saved_year=100, estimated_annual_value=4000)
        response = self.client.post(reverse("opportunity_action", args=[opportunity.pk]), {"action":"edit", "implementation_cost":"1200", "monthly_run_cost":"30", "time_to_value_days":"45", "automation_share_percent":"40"})
        self.assertEqual(response.status_code, 302)
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.state, AutomationOpportunity.State.EDITED)
        self.assertEqual(opportunity.implementation_cost, 1200)
        self.assertNotEqual(opportunity.estimated_hours_saved_year, 100)
        saved_share = opportunity.automation_share_percent
        self.client.post(reverse("assess_process", args=[process.pk]))
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.automation_share_percent, saved_share)
        self.assertEqual(opportunity.implementation_cost, 1200)
        response = self.client.post(reverse("opportunity_action", args=[opportunity.pk]), {"action":"measure", "actual_hours_saved_year":"120", "actual_annual_value":"4800"})
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.state, AutomationOpportunity.State.LIVE)
        self.assertEqual(opportunity.actual_annual_value, 4800)

    def test_owner_can_assess_all_catalog_processes(self):
        from .models import AutomationOpportunity, BusinessProcess
        BusinessProcess.objects.create(workspace=self.workspace, title="Quarter close", created_by=self.owner, updated_by=self.owner, weekly_volume=10, manual_minutes=30)
        response = self.client.post(reverse("opportunity_assess_all"))
        self.assertRedirects(response, reverse("opportunity_list"))
        self.assertEqual(AutomationOpportunity.objects.filter(workspace=self.workspace).count(), 1)

    def test_process_catalog_spreadsheet_import_creates_versioned_process(self):
        from .models import BusinessProcess, ImportBatch, ProcessVersion
        upload = SimpleUploadedFile("process.csv", b"process_name,owner,frequency,minutes_per_run,systems,manual_steps,pain_points\nInvoice matching,Finance,weekly,40,ERP;Email,Match invoice;Approve,Copy-paste errors\n", content_type="text/csv")
        preview = self.client.post(reverse("workspace_import"), {"file":upload,"target":"process_catalog"})
        self.assertEqual(preview.status_code, 200)
        batch = ImportBatch.objects.get(target=ImportBatch.Target.PROCESS_CATALOG)
        response = self.client.post(reverse("workspace_import_confirm", args=[batch.pk]))
        self.assertEqual(response.status_code, 302)
        process = BusinessProcess.objects.get(title="Invoice matching", workspace=self.workspace)
        self.assertEqual(process.weekly_volume, 1)
        self.assertEqual(process.systems, ["ERP", "Email"])
        self.assertEqual(process.current_version, 1)
        self.assertEqual(ProcessVersion.objects.filter(process=process).count(), 1)

    def test_restricted_process_gets_human_oversight_flag(self):
        from .models import AutomationOpportunity, BusinessProcess
        process = BusinessProcess.objects.create(workspace=self.workspace, title="Approve payments", risk="high", data_classification="restricted", created_by=self.owner, updated_by=self.owner, weekly_volume=40, manual_minutes=20, hourly_cost=60)
        self.client.post(reverse("assess_process", args=[process.pk]))
        opportunity = AutomationOpportunity.objects.get(process=process)
        self.assertTrue(opportunity.human_led)
        self.assertTrue(any("security" in item.lower() or "policy" in item.lower() for item in opportunity.prerequisites))

    def test_process_documents_capture_notes_and_text_uploads(self):
        from .models import BusinessProcess, ProcessDocument
        process = BusinessProcess.objects.create(workspace=self.workspace, title="Returns", created_by=self.owner, updated_by=self.owner)
        upload = SimpleUploadedFile("interview.md", b"Ask the shift lead before refunding.", content_type="text/markdown")
        response = self.client.post(reverse("process_document_add", args=[process.pk]), {"kind":"interview", "title":"Shift lead interview", "content":"Observed manual check.", "attachment":upload})
        self.assertEqual(response.status_code, 302)
        note = ProcessDocument.objects.get(process=process)
        self.assertIn("Ask the shift lead", note.content)
        self.assertEqual(note.source_filename, "interview.md")
