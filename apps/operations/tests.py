from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from apps.accounts.models import User
from apps.workspaces.models import Workspace, Membership, BusinessProcess, AutomationOpportunity
from apps.automations.models import Workflow, ExecutionJob, StepReceipt, Approval, ApprovalStep
from .models import Notification, AlertPreference
from .metrics import dashboard_metrics, business_analytics
from .monitoring import retry_job, retry_block_reason, job_timeline
from .notifications import notify
from .alert_scan import scan_alerts
from .email_delivery import deliver_one


class OperationsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="ops", email="ops@example.com")
        self.other = User.objects.create_user(username="other", email="other@example.com")
        self.ws = Workspace.objects.create(name="Operations")
        self.foreign = Workspace.objects.create(name="Other")
        Membership.objects.create(workspace=self.ws, user=self.owner, role="owner")
        Membership.objects.create(workspace=self.foreign, user=self.other, role="owner")
        self.flow = Workflow.objects.create(workspace=self.ws, owner=self.owner, name="Review", state="published", current_version=1)
        self.job = ExecutionJob.objects.create(workspace=self.ws, workflow=self.flow, requested_by=self.owner,
            idempotency_key="ops-test", state="failed", version_number=1, attempts=1,
            finished_at=timezone.now(), error="Provider rate limit reached",
            output_data={"logs": [{"step": "Check", "type": "validate", "status": "failed", "error": "secret token"}]})

    def test_dashboard_requires_login_and_is_scoped(self):
        self.assertEqual(self.client.get(reverse("ops_dashboard")).status_code, 302)
        self.client.force_login(self.other)
        response = self.client.get(reverse("ops_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["metrics"]["failed"], 0)
        self.assertEqual(self.client.get(reverse("ops_run_detail", args=[self.job.pk])).status_code, 404)

    def test_dashboard_and_pages_render(self):
        self.client.force_login(self.owner)
        for name in ("ops_dashboard", "ops_runs", "ops_analytics", "ops_notifications"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.assertEqual(self.client.get(reverse("ops_dashboard") + "?fragment=1").status_code, 200)

    def test_timeline_redacts_errors(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("ops_run_detail", args=[self.job.pk]) + "?status=1")
        self.assertNotContains(response, "secret token")
        self.assertEqual(response.json()["steps"][0]["explanation"], "A step failed. Check the workflow configuration and input.")

    def test_retry_reuses_job_and_blocks_uncertain_actions(self):
        StepReceipt.objects.create(job=self.job, step_key="0", state="started")
        self.assertTrue(retry_block_reason(self.job))
        with self.assertRaises(ValueError): retry_job(self.job)
        self.job.receipts.all().delete()
        retry_job(self.job)
        self.job.refresh_from_db()
        self.assertEqual(self.job.state, "queued")
        self.assertEqual(ExecutionJob.objects.count(), 1)

    def test_retry_requires_manager_and_current_version(self):
        Membership.objects.filter(workspace=self.ws, user=self.owner).update(role="viewer")
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(reverse("ops_run_retry", args=[self.job.pk])).status_code, 403)
        self.flow.current_version = 2
        self.flow.save()
        with self.assertRaises(ValueError): retry_job(self.job)

    def test_analytics_distinguishes_measured_and_estimated(self):
        process = BusinessProcess.objects.create(workspace=self.ws, title="Process", created_by=self.owner, updated_by=self.owner)
        AutomationOpportunity.objects.create(workspace=self.ws, process=process, title="Opportunity", created_by=self.owner,
            estimated_annual_value=1200, estimated_hours_saved_year=20, implementation_cost=100,
            monthly_run_cost=10, actual_annual_value=900, actual_hours_saved_year=15, measured_on=timezone.localdate())
        totals = business_analytics(self.ws)
        self.assertEqual(totals["annual_cost"], Decimal(220))
        self.assertEqual(totals["measured_estimate"], Decimal(1200))
        self.assertEqual(totals["measured_value"], Decimal(900))
        self.assertEqual(dashboard_metrics(self.ws)["failed"], 1)

    def test_scan_is_idempotent_and_scoped(self):
        scan_alerts()
        scan_alerts()
        self.assertEqual(Notification.objects.filter(workspace=self.ws, recipient=self.owner).count(), 1)
        self.assertFalse(Notification.objects.filter(workspace=self.foreign).exists())

    def test_approval_and_escalation_alerts(self):
        approval = Approval.objects.create(workspace=self.ws, workflow=self.flow, requester=self.owner)
        ApprovalStep.objects.create(approval=approval, position=1, reviewer=self.owner, state="pending", escalated_at=timezone.now())
        scan_alerts()
        self.assertTrue(Notification.objects.filter(kind="approval").exists())
        self.assertTrue(Notification.objects.filter(kind="escalation").exists())

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_email_opt_in_and_delivery(self):
        AlertPreference.objects.create(workspace=self.ws, user=self.owner, email_enabled=True, kinds=["failure"])
        notify(self.ws, [self.owner.pk, self.other.pk], "failure", "test", "Failed", "Check run", "/workspace/operations/")
        self.assertEqual(Notification.objects.count(), 1)
        self.assertTrue(deliver_one())
        self.assertEqual(Notification.objects.get().email_state, "sent")
        self.assertFalse(deliver_one())

    @patch("apps.operations.email_delivery.send_mail", side_effect=RuntimeError("SMTP"))
    def test_email_failure_retries_without_exposing_error(self, send):
        AlertPreference.objects.create(workspace=self.ws, user=self.owner, email_enabled=True, kinds=["failure"])
        notify(self.ws, [self.owner.pk], "failure", "test", "Failed", "Check run", "/workspace/operations/")
        deliver_one()
        item = Notification.objects.get()
        self.assertEqual(item.email_state, "queued")
        self.assertEqual(item.email_attempts, 1)
        self.assertGreater(item.email_due_at, timezone.now())

    def test_read_and_preferences_are_private(self):
        notify(self.ws, [self.owner.pk], "failure", "test", "Failed", "Check run", "/workspace/operations/")
        item = Notification.objects.get()
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse("ops_read", args=[item.pk])).status_code, 404)
        self.client.force_login(self.owner)
        self.client.post(reverse("ops_read", args=[item.pk]))
        item.refresh_from_db()
        self.assertIsNotNone(item.read_at)
        self.client.post(reverse("ops_notifications"), {"email_enabled": "on", "kinds": ["failure"]})
        self.assertTrue(AlertPreference.objects.get(workspace=self.ws, user=self.owner).email_enabled)

