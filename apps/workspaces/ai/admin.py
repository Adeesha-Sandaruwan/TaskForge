from django.contrib import admin
from ..models import AIReview, AIWorkspaceSettings, AIPromptTemplate, KnowledgeDocument

@admin.register(AIWorkspaceSettings)
class AIWorkspaceSettingsAdmin(admin.ModelAdmin):
    list_display = ("workspace", "provider", "model", "enabled", "allow_external_processing", "require_review", "updated_at")
    list_filter = ("provider", "enabled", "allow_external_processing")
    readonly_fields = ("updated_by", "updated_at")

@admin.register(KnowledgeDocument)
class KnowledgeDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "workspace", "classification", "approved_for_ai", "uploaded_by", "created_at")
    list_filter = ("classification", "approved_for_ai")
    search_fields = ("title", "content", "workspace__name")
    readonly_fields = ("uploaded_by", "created_at")

@admin.register(AIPromptTemplate)
class AIPromptTemplateAdmin(admin.ModelAdmin):
    list_display = ("title", "workspace", "purpose", "enabled", "created_by", "created_at")
    list_filter = ("purpose", "enabled")
    readonly_fields = ("created_by", "created_at")

@admin.register(AIReview)
class AIReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "workspace", "purpose", "model", "state", "created_by", "reviewed_by", "created_at")
    list_filter = ("state", "purpose", "model")
    search_fields = ("title", "content", "workspace__name", "created_by__email")
    readonly_fields = ("workspace", "created_by", "purpose", "title", "content", "sources", "model", "state", "reviewed_by", "review_note", "created_at", "reviewed_at")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False

