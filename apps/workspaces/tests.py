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

    def test_profile_and_import_screens_render(self):
        self.assertEqual(self.client.get(reverse("workspace_profile")).status_code, 200)
        self.assertEqual(self.client.get(reverse("workspace_import")).status_code, 200)
