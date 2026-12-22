from django.urls import path
from .views import resend_verification, signup

urlpatterns = [path("signup/", signup, name="signup"), path("resend-verification/", resend_verification, name="resend_verification")]
