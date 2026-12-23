from django.urls import path
from . import views
urlpatterns=[path("",views.workflow_list,name="workflow_list"),path("new/",views.workflow_create,name="workflow_create"),path("<int:workflow_id>/",views.workflow_detail,name="workflow_detail"),path("connectors/",views.connector_list,name="connector_list"),path("connectors/<int:connector_id>/action/",views.connector_action,name="connector_action"),path("approvals/",views.approval_inbox,name="approval_inbox"),path("approvals/<int:approval_id>/action/",views.approval_action,name="approval_action")]
