from django.urls import path
from . import release_views, search_views

urlpatterns = [
    path("search/", search_views.search, name="control_search"),
    path("releases/", release_views.releases, name="control_releases"),
    path("schedules/", release_views.schedules, name="control_schedules"),
    path("schedules/<int:pk>/edit/", release_views.schedules, name="control_schedule_edit"),
]

