from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path
from apps.accounts.forms import EmailAuthenticationForm
from apps.core.views import home, health
from apps.workspaces.views import dashboard

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/signup/", include("apps.accounts.urls")),
    path("accounts/login/", LoginView.as_view(authentication_form=EmailAuthenticationForm, template_name="accounts/login.html"), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("workspace/", dashboard, name="workspace_dashboard"),
    path("health/", health, name="health"),
    path("", home, name="home"),
]
