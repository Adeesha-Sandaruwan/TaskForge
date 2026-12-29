from datetime import time, timedelta
from unittest.mock import patch
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.accounts.models import User
from apps.workspaces.models import Workspace, Membership, BusinessProcess
from apps.automations.models import Workflow, WorkflowVersion, ExecutionJob
from apps.operations.models import Notification
from .models import Environment, Release, Schedule, ReportSchedule, ReportRun, Incident, UsageLimit, UsageEvent
from .releases import propose_release, review_release
from .scheduling import next_slot, queue_due_schedules
from .reporting import run_due_reports
from .incidents import scan_incidents
from .usage import reserve_usage
from .governance import archive_processes, duplicate_processes


class ControlTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user(username="owner",email="owner@example.com")
        self.admin=User.objects.create_user(username="admin",email="admin@example.com")
        self.other=User.objects.create_user(username="other",email="other@example.com")
        self.ws=Workspace.objects.create(name="Control")
        self.foreign=Workspace.objects.create(name="Other")
        for user,ws,role in [(self.user,self.ws,"owner"),(self.admin,self.ws,"admin"),(self.other,self.foreign,"owner")]:
            Membership.objects.create(workspace=ws,user=user,role=role)
        self.flow=Workflow.objects.create(workspace=self.ws,owner=self.user,name="Report",risk="low",
            state="published",current_version=1,definition={"steps":[{"type":"action","set":{"ready":True}}]})
        WorkflowVersion.objects.create(workflow=self.flow,number=1,definition=self.flow.definition,editor=self.user)
        self.env=Environment.objects.create(workspace=self.ws,name="Production",kind="production")

    def release(self):
        release=propose_release(self.env,self.flow,self.user,"Initial")
        return review_release(release.pk,self.ws,self.admin,True,"Reviewed")

    def test_independent_release_and_rollback(self):
        release=propose_release(self.env,self.flow,self.user,"Initial")
        with self.assertRaises(PermissionDenied): review_release(release.pk,self.ws,self.user,True,"Mine")
        release=review_release(release.pk,self.ws,self.admin,True,"Reviewed")
        second=propose_release(self.env,self.flow,self.user,"Update")
        review_release(second.pk,self.ws,self.admin,True,"Reviewed")
        release.refresh_from_db()
        self.assertEqual(release.state,"superseded")
        rollback=propose_release(self.env,self.flow,self.user,"Rollback",release)
        self.assertEqual(rollback.definition,release.definition)
        self.assertEqual(rollback.state,"pending")

    def test_schedule_is_idempotent_and_blocks_stopped_workflow(self):
        rule=Schedule.objects.create(workspace=self.ws,owner=self.user,release=self.release(),name="Daily",
            frequency="daily",local_time=time(8),timezone_name="Asia/Colombo",enabled=True,next_run=timezone.now(),payload={})
        queue_due_schedules();queue_due_schedules()
        self.assertEqual(ExecutionJob.objects.filter(workspace=self.ws).count(),1)
        rule.refresh_from_db()
        self.flow.emergency_stopped=True;self.flow.save()
        rule.next_run=timezone.now()-timedelta(minutes=1);rule.save()
        queue_due_schedules();rule.refresh_from_db()
        self.assertFalse(rule.enabled)
        self.assertTrue(rule.last_error)

    def test_month_end_and_timezone(self):
        from datetime import datetime, timezone as utc
        rule=Schedule(frequency="monthly",monthday=31,local_time=time(8),timezone_name="Asia/Colombo")
        result=next_slot(rule,datetime(2027,2,1,tzinfo=utc.utc))
        self.assertEqual(result.day,28)
        self.assertGreater(result,datetime(2027,2,1,tzinfo=utc.utc))

    def test_reports_and_incidents_deduplicate(self):
        rule=ReportSchedule.objects.create(workspace=self.ws,owner=self.user,name="Weekly",frequency="weekly",
            local_time=time(8),enabled=True,next_run=timezone.now(),timezone_name="UTC")
        run_due_reports();run_due_reports()
        self.assertEqual(ReportRun.objects.filter(schedule=rule).count(),1)
        job=ExecutionJob.objects.create(workspace=self.ws,workflow=self.flow,requested_by=self.user,
            state="failed",idempotency_key="failed")
        scan_incidents();scan_incidents()
        self.assertEqual(Incident.objects.filter(job=job).count(),1)

    def test_usage_limits(self):
        UsageLimit.objects.create(workspace=self.ws,kind="ai",monthly_limit=1)
        reserve_usage(self.ws.pk,"ai","one")
        reserve_usage(self.ws.pk,"ai","one")
        with self.assertRaises(ValueError): reserve_usage(self.ws.pk,"ai","two")
        self.assertEqual(UsageEvent.objects.filter(workspace=self.ws).count(),1)

    def test_search_and_pages_are_scoped(self):
        self.client.force_login(self.other)
        for name in ("control_releases","control_schedules","control_search","control_reports","control_incidents",
                     "control_kpis","control_usage","control_data","control_marketplace","control_security"):
            self.assertEqual(self.client.get(reverse(name)).status_code,200,name)
        response=self.client.get(reverse("control_search"),{"q":"Report"})
        self.assertEqual(response.context["results"],[])

    def test_duplicate_archive_creates_version(self):
        a=BusinessProcess.objects.create(workspace=self.ws,title="Site Report",created_by=self.user,updated_by=self.user)
        BusinessProcess.objects.create(workspace=self.ws,title="Site-Report",created_by=self.user,updated_by=self.user)
        self.assertEqual(len(duplicate_processes(self.ws)),1)
        archive_processes(self.ws,self.user,[a.pk])
        a.refresh_from_db()
        self.assertEqual(a.lifecycle,"archived")
        self.assertEqual(a.versions.count(),1)

    def test_scheduled_external_action_is_disabled(self):
        self.flow.definition={"steps":[{"type":"action","operation":"email.send","connector_id":123}]}
        WorkflowVersion.objects.filter(workflow=self.flow,number=1).update(definition=self.flow.definition)
        release=self.release()
        rule=Schedule.objects.create(workspace=self.ws,owner=self.user,release=release,name="Unsafe",
            frequency="daily",local_time=time(8),enabled=True,next_run=timezone.now(),payload={})
        queue_due_schedules()
        rule.refresh_from_db()
        self.assertFalse(rule.enabled)
        self.assertFalse(ExecutionJob.objects.filter(workspace=self.ws).exists())

    def test_recurring_external_plan_requires_independent_review(self):
        from apps.automations.models import Connector
        from .schedule_review import planned_actions, plan_hash, review_schedule
        connector=Connector.objects.create(workspace=self.ws,created_by=self.user,name="Mail",
            provider="email",status="connected",config={"vendor":"gmail"})
        definition={"steps":[{"type":"action","operation":"email.send","connector_id":connector.pk,
            "input":{"to":"team@example.com","subject":"Update","body":"Daily update"}}]}
        WorkflowVersion.objects.filter(workflow=self.flow,number=1).update(definition=definition)
        release=self.release()
        rule=Schedule.objects.create(workspace=self.ws,owner=self.user,release=release,name="Mail",
            frequency="daily",local_time=time(8),enabled=True,next_run=timezone.now(),payload={})
        changes=planned_actions(release,{},self.ws)
        with self.assertRaises(PermissionDenied): review_schedule(rule,self.user,plan_hash(rule,changes))
        review_schedule(rule,self.admin,plan_hash(rule,changes))
        queue_due_schedules()
        job=ExecutionJob.objects.get(workspace=self.ws)
        self.assertEqual(job.planned_changes,changes)

    def test_viewer_cannot_manage_or_search_private_knowledge(self):
        Membership.objects.filter(workspace=self.ws,user=self.admin).update(role="viewer")
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(reverse("control_data"),{"action":"archive"}).status_code,403)
        self.assertEqual(self.client.post(reverse("control_usage"),{"kind":"ai","monthly_limit":10}).status_code,403)

    def test_mfa_secret_is_encrypted(self):
        from .mfa_adapter import EncryptedMFAAdapter
        from cryptography.fernet import Fernet
        from django.test import override_settings
        adapter=EncryptedMFAAdapter()
        with override_settings(MFA_ENCRYPTION_KEY=Fernet.generate_key().decode()):
            encrypted=adapter.encrypt("test-secret")
            self.assertNotIn("test-secret",encrypted)
            self.assertEqual(adapter.decrypt(encrypted),"test-secret")

    def test_release_comparison_and_schedule_preview(self):
        release=self.release()
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("control_release_compare",args=[release.pk])).status_code,200)
        response=self.client.post(reverse("control_schedules"),{
            "action":"preview","name":"Daily","release":release.pk,"frequency":"daily",
            "local_time":"08:00","weekday":0,"monthday":1,"timezone_name":"Asia/Colombo","payload":"{}"})
        self.assertEqual(response.status_code,200)
        self.assertIsNotNone(response.context["preview"])
        self.assertFalse(Schedule.objects.exists())

