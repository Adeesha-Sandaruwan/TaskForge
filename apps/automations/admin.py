from django.contrib import admin
from .models import Approval, Connector, ConnectorEvent, Simulation, Workflow, WorkflowVersion
@admin.register(Workflow)
class WorkflowAdmin(admin.ModelAdmin): list_display=("name","workspace","owner","state","risk","emergency_stopped","updated_at");list_filter=("state","risk","emergency_stopped");search_fields=("name","workspace__name")
@admin.register(Connector)
class ConnectorAdmin(admin.ModelAdmin): list_display=("name","workspace","provider","status","last_checked");list_filter=("provider","status");readonly_fields=("secret_reference",)
@admin.register(Approval)
class ApprovalAdmin(admin.ModelAdmin): list_display=("workflow","workspace","requester","approver","state","expires_at");list_filter=("state",);readonly_fields=tuple(f.name for f in Approval._meta.fields)
admin.site.register(WorkflowVersion);admin.site.register(Simulation);admin.site.register(ConnectorEvent)

