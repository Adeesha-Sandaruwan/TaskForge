from django.urls import path
from . import views
from . import drive_views
from . import drive_selection_views

urlpatterns = [
    path("", views.home, name="ai_home"),
    path("ask/", views.ask, name="ai_ask"),
    path("settings/", views.settings_view, name="ai_settings"),
    path("knowledge/", views.knowledge, name="ai_knowledge"),
    path("knowledge/<int:document_id>/approval/", views.knowledge_approval, name="ai_knowledge_approval"),
    path("process-document/<int:document_id>/approval/", views.process_document_approval, name="ai_process_document_approval"),
    path("prompts/", views.prompts, name="ai_prompts"),
    path("reviews/", views.review_list, name="ai_reviews"),
    path("reviews/<int:review_id>/", views.review_detail, name="ai_review_detail"),
    path(
    "drive/connect/",
    drive_views.drive_connect,
    name="drive_connect",
),

path(
    "drive/callback/",
    drive_views.drive_callback,
    name="drive_callback",
),

path(
    "drive/disconnect/",
    drive_views.drive_disconnect,
    name="drive_disconnect",
),

    path(
        "drive/files/",
        drive_selection_views.drive_files,
        name="drive_files",
    ),
    path(
        "drive/selection/",
        drive_selection_views.drive_selection,
        name="drive_selection",
    ),
]
