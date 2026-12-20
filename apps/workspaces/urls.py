from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="workspace_dashboard"),
    path("create/", views.create_workspace, name="workspace_create"),
    path("team/<int:membership_id>/update/", views.update_member, name="workspace_member_update"),
    path("switch/<int:workspace_id>/", views.switch_workspace, name="workspace_switch"),
    path("profile/", views.profile, name="workspace_profile"),
    path("team/invite/", views.invite_member, name="workspace_invite"),
    path("team/accept/<str:token>/", views.accept_invitation, name="workspace_invitation_accept"),
    path("imports/", views.import_csv, name="workspace_import"),
    path("imports/sample.csv", views.sample_csv, name="workspace_import_sample"),
    path("imports/<int:batch_id>/confirm/", views.confirm_import, name="workspace_import_confirm"),
    path("preferences/", views.preferences, name="preferences"),
]
