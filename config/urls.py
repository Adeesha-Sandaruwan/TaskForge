from django.contrib import admin
from django.urls import path
from apps.core.views import home, health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("", home, name="home"),
]
