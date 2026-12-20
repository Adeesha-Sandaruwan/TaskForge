from django.contrib import admin
from django.urls import include, path
from apps.core.views import home, health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("accounts/login/", include("django.contrib.auth.urls")),
    path("workspace/", include("apps.workspaces.urls")),
    path("health/", health, name="health"),
    path("", home, name="home"),
]
