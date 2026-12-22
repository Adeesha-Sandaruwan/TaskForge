from django.contrib import admin
from .models import AuditEvent, AutomationOpportunity, BusinessProcess, ImportBatch, Invitation, Membership, ProcessDocument, ProcessVersion, Workspace

class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0

@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ("name", "industry", "currency_code", "company_size", "timezone", "created_at")
    search_fields = ("name", "industry")
    inlines = (MembershipInline,)

@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("workspace", "user", "role", "joined_at")
    list_filter = ("role",)
    search_fields = ("workspace__name", "user__email")

@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = ("email", "workspace", "role", "expires_at", "accepted_at")
    readonly_fields = ("token", "created_at", "accepted_at")
    search_fields = ("email", "workspace__name")

@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ("filename", "workspace", "row_count", "valid_count", "committed_at")
    readonly_fields = ("workspace", "created_by", "filename", "headers", "preview_rows", "records", "errors", "created_at", "committed_at")

@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "workspace", "actor", "action", "target")
    list_filter = ("action",)
    search_fields = ("workspace__name", "actor__email", "target")
    readonly_fields = ("workspace", "actor", "action", "target", "details", "created_at")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False

@admin.register(BusinessProcess)
class BusinessProcessAdmin(admin.ModelAdmin):
    list_display = ("title", "workspace", "team", "owner", "risk", "lifecycle", "updated_at")
    list_filter = ("lifecycle", "risk", "data_classification", "automation_state")
    search_fields = ("title", "team", "purpose", "workspace__name")
    readonly_fields = ("created_by", "updated_by", "created_at", "updated_at", "current_version")

@admin.register(ProcessVersion)
class ProcessVersionAdmin(admin.ModelAdmin):
    list_display = ("process", "version", "editor", "created_at")
    readonly_fields = ("process", "version", "editor", "snapshot", "change_note", "created_at")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False

@admin.register(ProcessDocument)
class ProcessDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "process", "kind", "uploaded_by", "created_at")
    search_fields = ("title", "process__title", "content")
    readonly_fields = ("uploaded_by", "created_at")

@admin.register(AutomationOpportunity)
class AutomationOpportunityAdmin(admin.ModelAdmin):
    list_display = ("title", "process", "score", "state", "human_led", "updated_at")
    list_filter = ("state", "human_led")
    search_fields = ("title", "process__title", "workspace__name")
    readonly_fields = ("created_by", "created_at", "updated_at")

from .ai import admin as ai_admin
