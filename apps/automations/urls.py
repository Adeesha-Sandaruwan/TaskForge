from django.urls import path
from . import views
from . import runtime_views, version_views, documentation, library_views, oauth_views, governance_views, webhooks, webhook_views
urlpatterns=[path("webhooks/receive/<int:subscription_id>/",webhooks.receive,name="webhook_receive"),path("webhooks/",webhook_views.subscriptions,name="webhook_subscriptions"),path("webhooks/<int:subscription_id>/revoke/",webhook_views.revoke,name="webhook_revoke"),path("governance/policies/",governance_views.policy_settings,name="approval_policies"),path("governance/emergency/",governance_views.emergency_control,name="automation_emergency"),path("approvals/<int:approval_id>/control/",governance_views.approval_control,name="approval_control"),path("jobs/<int:job_id>/control/",runtime_views.control_job,name="workflow_job_control"),path("connectors/oauth/callback/",oauth_views.oauth_callback,name="connector_callback"),path("connectors/<int:connector_id>/connect/",oauth_views.oauth_start,name="connector_oauth_start"),path("templates/",library_views.template_library,name="workflow_templates"),path("templates/<int:template_id>/use/",library_views.use_template,name="workflow_template_use"),path("",views.workflow_list,name="workflow_list"),path("new/",views.workflow_create,name="workflow_create"),path("<int:workflow_id>/",views.workflow_detail,name="workflow_detail"),path("<int:workflow_id>/documentation/",documentation.workflow_documentation,name="workflow_documentation"),path("<int:workflow_id>/versions/",version_views.version_compare,name="workflow_versions"),path("<int:workflow_id>/versions/<int:version_id>/restore/",version_views.version_restore,name="workflow_version_restore"),path("<int:workflow_id>/enqueue/",runtime_views.enqueue_job,name="workflow_enqueue"),path("<int:workflow_id>/preview/",runtime_views.preview_job,name="workflow_preview"),path("connectors/",views.connector_list,name="connector_list"),path("connectors/<int:connector_id>/action/",views.connector_action,name="connector_action"),path("approvals/",views.approval_inbox,name="approval_inbox"),path("approvals/<int:approval_id>/action/",views.approval_action,name="approval_action")]









