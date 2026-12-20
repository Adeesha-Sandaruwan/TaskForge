def auth_ui(request):
    from django.conf import settings
    return {"google_login_enabled": settings.GOOGLE_LOGIN_ENABLED}
