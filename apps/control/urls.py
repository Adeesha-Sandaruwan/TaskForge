from django.urls import path
from . import release_views, search_views, report_views, incident_views, kpi_views, usage_views, admin_views, security_views

urlpatterns = [
    path("releases/<int:pk>/compare/", release_views.release_compare, name="control_release_compare"),
    path("security/", security_views.security, name="control_security"),
    path("data/", admin_views.data_admin, name="control_data"),
    path("marketplace/", admin_views.marketplace, name="control_marketplace"),
    path("usage/", usage_views.usage, name="control_usage"),
    path("kpis/", kpi_views.kpis, name="control_kpis"),
    path("kpis/<int:pk>/", kpi_views.kpis, name="control_kpi_edit"),
    path("incidents/", incident_views.incidents, name="control_incidents"),
    path("incidents/<int:pk>/", incident_views.incidents, name="control_incident_detail"),
    path("reports/", report_views.reports, name="control_reports"),
    path("reports/<int:pk>/", report_views.report_detail, name="control_report_detail"),
    path("search/", search_views.search, name="control_search"),
    path("releases/", release_views.releases, name="control_releases"),
    path("schedules/", release_views.schedules, name="control_schedules"),
    path("schedules/<int:pk>/edit/", release_views.schedules, name="control_schedule_edit"),
    path("schedules/<int:pk>/review/", release_views.schedule_review, name="control_schedule_review"),
]

