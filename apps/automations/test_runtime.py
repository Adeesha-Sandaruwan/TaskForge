from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase, SimpleTestCase, override_settings
from django.utils import timezone
from apps.accounts.models import User
from apps.workspaces.models import Workspace, Membership
from .engine import evaluate
from .jobs import claim_job, run_job
from .models import Workflow, ExecutionJob, StepReceipt, Connector
from .providers import validate_action
from .secrets import seal, unseal

class NestedEngineTests(SimpleTestCase):
    def test_branch_and_loop_use_item_context(self):
        steps=[{"type":"loop","field":"items","body":[{"type":"branch","field":"item.ok","value":True,"then":[{"type":"action","set":{"last":"{{item.name}}"}}]}]}]
        result=evaluate(steps,{"items":[{"ok":False,"name":"A"},{"ok":True,"name":"B"}]})
        self.assertEqual(result["state"],"succeeded");self.assertEqual(result["output"]["last"],"B");self.assertNotIn("item",result["output"])
    def test_bounded_branch_cycles_fail(self):
        result=evaluate([{"type":"branch","field":"x","value":1,"else_index":0}],{})
        self.assertEqual(result["state"],"failed")
    @override_settings()
    def test_credential_roundtrip(self):
        import os
        from cryptography.fernet import Fernet
        with patch.dict(os.environ,{"CONNECTOR_ENCRYPTION_KEY":Fernet.generate_key().decode()}):
            value=seal({"access_token":"secret"});self.assertNotIn("secret",value);self.assertEqual(unseal(value)["access_token"],"secret")

class LeaseTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(email="lease@example.com",username="lease")
        self.ws=Workspace.objects.create(name="Lease")
        Membership.objects.create(workspace=self.ws,user=self.user,role="owner")
        self.workflow=Workflow.objects.create(workspace=self.ws,owner=self.user,name="Run",state="published",current_version=1)
    def test_expired_lease_with_started_action_is_not_retried(self):
        job=ExecutionJob.objects.create(workflow=self.workflow,workspace=self.ws,requested_by=self.user,idempotency_key="lease",state="running",lease_until=timezone.now()-timedelta(seconds=1))
        StepReceipt.objects.create(job=job,step_key="0",state="started")
        self.assertIsNone(claim_job());job.refresh_from_db();self.assertEqual(job.state,"failed")
    def test_snapshot_executes_even_if_draft_data_changes(self):
        job=ExecutionJob.objects.create(workflow=self.workflow,workspace=self.ws,requested_by=self.user,idempotency_key="snap",version_number=1,definition_snapshot={"steps":[{"type":"action","set":{"value":"approved"}}]})
        self.workflow.definition={"steps":[{"type":"action","set":{"value":"changed"}}]};self.workflow.save()
        run_job(claim_job());job.refresh_from_db();self.assertEqual(job.output_data["output"]["value"],"approved")
    def test_unknown_provider_operation_is_rejected(self):
        c=Connector.objects.create(workspace=self.ws,created_by=self.user,name="CRM",provider="crm",config={"vendor":"hubspot"})
        with self.assertRaises(ValueError): validate_action(c,"delete.everything",{})

    def test_unreviewed_run_is_rejected(self):
        from django.urls import reverse
        self.client.force_login(self.user)
        session=self.client.session;session["workspace_id"]=self.ws.pk;session.save()
        response=self.client.post(reverse("workflow_enqueue",args=[self.workflow.pk]),{"preview_token":"invalid"})
        self.assertEqual(response.status_code,403);self.assertFalse(ExecutionJob.objects.exists())

    @patch("apps.automations.providers.execute_action")
    def test_worker_rejects_action_outside_reviewed_plan(self, execute):
        job=ExecutionJob.objects.create(workflow=self.workflow,workspace=self.ws,requested_by=self.user,idempotency_key="unreviewed",definition_snapshot={"steps":[{"type":"action","connector_id":1,"operation":"email.send","input":{"to":"example@example.com"}}]})
        run_job(claim_job());job.refresh_from_db()
        self.assertEqual(job.state,"failed");execute.assert_not_called()
