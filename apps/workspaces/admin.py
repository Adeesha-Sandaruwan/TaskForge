from django.contrib import admin
from .models import AuditEvent, ImportBatch, Invitation, Membership, Workspace

class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0

@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ("name", "industry", "company_size", "timezone", "created_at")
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
    list_filter = ("role",)
    search_fields = ("email", "workspace__name")
    readonly_fields = ("token", "created_at", "accepted_at")

@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ("filename", "workspace", "row_count", "valid_count", "committed_at", "created_at")
    readonly_fields = ("workspace", "created_by", "filename", "headers", "preview_rows", "records", "errors", "created_at", "committed_at")

@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "workspace", "actor", "action", "target")
    list_filter = ("action",)
    search_fields = ("workspace__name", "actor__email", "target")
    readonly_fields = ("workspace", "actor", "action", "target", "details", "created_at")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
