from django.contrib import admin
from allauth.account.views import LoginView
from django.contrib.auth.views import LogoutView
from django.urls import include, path
from apps.core.views import home, health, readiness

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("accounts/login/", LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("accounts/2fa/", include("allauth.mfa.urls")),
    path("accounts/", include("allauth.urls")),
    path("workspace/automation/", include("apps.automations.urls")),
    path("workspace/operations/", include("apps.operations.urls")),
    path("workspace/control/", include("apps.control.urls")),
    path("workspace/ai/", include("apps.workspaces.ai.urls")),
    path("workspace/", include("apps.workspaces.urls")),
    path("health/", health, name="health"),
    path("health/ready/", readiness, name="readiness"),
    path("", home, name="home"),
]
 






