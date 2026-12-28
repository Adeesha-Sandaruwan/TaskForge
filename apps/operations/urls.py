from django.urls import path
from . import analytics_views, dashboard_views, notification_views, run_views

urlpatterns = [
    path("", dashboard_views.dashboard, name="ops_dashboard"),
    path("runs/", run_views.runs, name="ops_runs"),
    path("runs/<int:pk>/", run_views.run_detail, name="ops_run_detail"),
    path("runs/<int:pk>/retry/", run_views.retry, name="ops_run_retry"),
    path("analytics/", analytics_views.analytics, name="ops_analytics"),
    path("notifications/", notification_views.inbox, name="ops_notifications"),
    path("notifications/read/", notification_views.mark_read, name="ops_read_all"),
    path("notifications/<int:pk>/read/", notification_views.mark_read, name="ops_read"),
]

