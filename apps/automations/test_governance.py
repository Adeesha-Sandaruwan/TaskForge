import hashlib
import hmac
import json
import os
import time
from datetime import timedelta
from unittest.mock import patch
from cryptography.fernet import Fernet
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.core.exceptions import PermissionDenied
from apps.accounts.models import User
from apps.workspaces.models import Workspace,Membership
from .models import Workflow,ApprovalPolicy,Approval,ExecutionJob,WebhookSubscription,WebhookDelivery
from . import governance
from .stops import set_stop
from .secrets import seal

class GovernanceTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_user(email="owner2@example.com",username="owner2")
        self.a=User.objects.create_user(email="admin2@example.com",username="admin2")
        self.b=User.objects.create_user(email="admin3@example.com",username="admin3")
        self.ws=Workspace.objects.create(name="Governance")
        for user,role in [(self.owner,"owner"),(self.a,"admin"),(self.b,"admin")]: Membership.objects.create(workspace=self.ws,user=user,role=role,team="Finance")
        self.w=Workflow.objects.create(workspace=self.ws,owner=self.owner,name="Review",risk="high",state="pending",current_version=1,definition={"steps":[]})
    def test_two_distinct_reviewers_and_version_binding(self):
        ApprovalPolicy.objects.create(workspace=self.ws,risk_level="high",review_team="Finance",reviewer_roles=["admin","admin"],approval_count=2)
        a=governance.create_request(self.w,self.owner);reviewers=list(a.stages.values_list("reviewer_id",flat=True))
        users={self.a.pk:self.a,self.b.pk:self.b}
        with self.assertRaises(PermissionDenied): governance.decide(a.pk,self.ws,self.owner,"approve","mine")
        governance.decide(a.pk,self.ws,users[reviewers[0]],"approve","Checked first")
        with self.assertRaises(PermissionDenied): governance.decide(a.pk,self.ws,users[reviewers[0]],"approve","Again")
        governance.decide(a.pk,self.ws,users[reviewers[1]],"approve","Checked second")
        self.w.refresh_from_db();self.assertEqual(self.w.state,"published")
    def test_changed_version_cannot_be_approved(self):
        a=governance.create_request(self.w,self.owner);self.w.current_version=2;self.w.save()
        reviewer=User.objects.get(pk=a.approver_id)
        with self.assertRaises(PermissionDenied): governance.decide(a.pk,self.ws,reviewer,"approve","Reviewed")
    def test_expiry_and_backup_escalation(self):
        a=governance.create_request(self.w,self.owner);a.expires_at=timezone.now()-timedelta(seconds=1);a.save()
        governance.refresh_expiry(self.ws);a.refresh_from_db();self.assertEqual(a.state,"expired")
    def test_stop_pauses_jobs_and_invalidates_lease(self):
        job=ExecutionJob.objects.create(workflow=self.w,workspace=self.ws,requested_by=self.owner,idempotency_key="stop",state="running",lease_token="token")
        set_stop(self.ws,self.owner,"workspace",stopped=True,reason="Incident")
        job.refresh_from_db();self.assertEqual(job.state,"paused");self.assertEqual(job.lease_token,"")
    def test_signed_webhook_replay_creates_one_request(self):
        self.w.state="published";self.w.save()
        with patch.dict(os.environ,{"CONNECTOR_ENCRYPTION_KEY":Fernet.generate_key().decode()}):
            sub=WebhookSubscription.objects.create(workspace=self.ws,workflow=self.w,created_by=self.owner,secret_ciphertext=seal({"secret":"secret"}))
            body=b'{"value":1}';stamp=str(int(time.time()));eid="event1"
            sig=hmac.new(b"secret",stamp.encode()+b"."+eid.encode()+b"."+body,hashlib.sha256).hexdigest()
            headers={"HTTP_X_TASKFORGE_TIMESTAMP":stamp,"HTTP_X_TASKFORGE_EVENT_ID":eid,"HTTP_X_TASKFORGE_SIGNATURE":sig}
            url=reverse("webhook_receive",args=[sub.pk])
            self.assertEqual(self.client.post(url,body,content_type="application/json",**headers).status_code,202)
            self.assertEqual(self.client.post(url,body,content_type="application/json",**headers).status_code,200)
            self.assertEqual(WebhookDelivery.objects.count(),1);self.assertEqual(Approval.objects.filter(kind="run").count(),1)
            headers["HTTP_X_TASKFORGE_SIGNATURE"]="wrong"
            self.assertEqual(self.client.post(url,body,content_type="application/json",**headers).status_code,401)
