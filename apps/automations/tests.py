from django.test import TestCase
from django.urls import reverse
from apps.accounts.models import User
from apps.workspaces.models import Membership, Workspace
from .models import Approval, Connector, Workflow

class AutomationTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(email="flow@example.com",username="flow",password="safe-pass-239!")
        self.ws=Workspace.objects.create(name="Flow Co")
        Membership.objects.create(workspace=self.ws,user=self.user,role="owner")
        self.client.force_login(self.user);session=self.client.session;session["workspace_id"]=self.ws.pk;session.save()
    def test_workflow_create_version_and_simulate_without_external_action(self):
        response=self.client.post(reverse("workflow_create"),{"name":"Review","description":"Invoice","risk":"high","definition_text":"[{\"type\":\"trigger\",\"name\":\"New invoice\"},{\"type\":\"branch\",\"name\":\"Amount check\"}]"})
        workflow=Workflow.objects.get(workspace=self.ws);self.assertEqual(workflow.current_version,1)
        self.client.post(reverse("workflow_detail",args=[workflow.pk]),{"action":"simulate","name":workflow.name,"description":"Invoice","risk":"high","definition_text":"[{\"type\":\"trigger\",\"name\":\"New invoice\"}]"})
        self.assertEqual(workflow.simulations.count(),1);self.assertFalse(workflow.simulations.first().result["external_actions_executed"])
    def test_workspace_scoped_connector_and_approval_prevent_self_approval(self):
        workflow=Workflow.objects.create(workspace=self.ws,name="Publish",owner=self.user,definition={"steps":[]})
        approval=Approval.objects.create(workspace=self.ws,workflow=workflow,requester=self.user,approver=self.user)
        response=self.client.post(reverse("approval_action",args=[approval.pk]),{"action":"approve","reason":"self"})
        self.assertEqual(response.status_code,403)
        other=Workspace.objects.create(name="Other")
        connector=Connector.objects.create(workspace=other,provider="crm",name="Other",created_by=self.user)
        response=self.client.post(reverse("connector_action",args=[connector.pk]),{"action":"disconnect"})
        self.assertEqual(response.status_code,404)
from django.test import SimpleTestCase
from .engine import evaluate
class EvaluatorTests(SimpleTestCase):
 def test_transform_condition_and_branch(self):
  result=evaluate([{"type":"transform","name":"Clean","source":"name","target":"clean_name","operation":"trim"},{"type":"condition","name":"Check","field":"approved","operator":"eq","value":True},{"type":"action","name":"Set","set":{"status":"ready"}}],{"name":" Ada ","approved":True})
  self.assertEqual(result["output"]["clean_name"],"Ada");self.assertEqual(result["output"]["status"],"ready")
 def test_failure_timeout_and_unusual_paths_are_reported(self):
  steps=[{"type":"trigger","name":"Start"}]
  self.assertEqual(evaluate(steps,{},"failure")["state"],"failed")
  self.assertEqual(evaluate(steps,{},"timeout")["logs"][0]["error"],"Simulated timeout")
  self.assertIn("warning",evaluate(steps,{},"unusual_input")["logs"][0])
from .models import ExecutionJob

class JobQueueTests(TestCase):
 def setUp(self):
  self.user=User.objects.create_user(email="queue@example.com",username="queue",password="safe-pass-239!");self.ws=Workspace.objects.create(name="Queue Co");Membership.objects.create(workspace=self.ws,user=self.user,role="owner");self.client.force_login(self.user);session=self.client.session;session["workspace_id"]=self.ws.pk;session.save()
 def test_enqueued_job_is_idempotent_and_keeps_sample(self):
  w=Workflow.objects.create(workspace=self.ws,name="Safe",owner=self.user,state="published",definition={"steps":[]})
  preview=self.client.post(reverse("workflow_preview",args=[w.pk]),{"sample_payload":"{\"count\":4}"})
  data={"idempotency_key":"same-run","preview_token":preview.context["preview_token"]}
  self.client.post(reverse("workflow_enqueue",args=[w.pk]),data);self.client.post(reverse("workflow_enqueue",args=[w.pk]),data)
  self.assertEqual(ExecutionJob.objects.count(),1);self.assertEqual(ExecutionJob.objects.first().input_data,{"count":4})
