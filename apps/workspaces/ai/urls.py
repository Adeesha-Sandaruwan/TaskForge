from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="ai_home"),
    path("ask/", views.ask, name="ai_ask"),
    path("settings/", views.settings_view, name="ai_settings"),
    path("knowledge/", views.knowledge, name="ai_knowledge"),
    path("knowledge/<int:document_id>/approval/", views.knowledge_approval, name="ai_knowledge_approval"),
    path("prompts/", views.prompts, name="ai_prompts"),
    path("reviews/", views.review_list, name="ai_reviews"),
    path("reviews/<int:review_id>/", views.review_detail, name="ai_review_detail"),
    path("process-document/<int:document_id>/approval/", views.process_document_approval, name="ai_process_document_approval"),
]
    path("process-document/<int:document_id>/approval/", views.process_document_approval, name="ai_process_document_approval"),

