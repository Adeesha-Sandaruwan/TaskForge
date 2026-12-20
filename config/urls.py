from django.contrib import admin
from django.contrib.auth.views import LoginView
from django.urls import include, path
from apps.core.views import home, health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("accounts/login/", LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("accounts/", include("allauth.urls")),
    path("workspace/", include("apps.workspaces.urls")),
    path("health/", health, name="health"),
    path("", home, name="home"),
]
