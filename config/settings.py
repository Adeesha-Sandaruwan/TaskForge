from pathlib import Path
import environ

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env(DEBUG=(bool, True))
environ.Env.read_env(BASE_DIR / ".env")
SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-change-me")
DEBUG = env.bool("DJANGO_DEBUG", default=True)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "django.contrib.sites",
    "allauth", "allauth.account", "allauth.socialaccount", "allauth.socialaccount.providers.google", "allauth.mfa",
    "apps.core", "apps.accounts", "apps.workspaces", "apps.automations", "apps.operations", "apps.control",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "apps.core.observability.RequestMetricsMiddleware", "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware", "allauth.account.middleware.AccountMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True, "OPTIONS": {"context_processors": ["django.template.context_processors.request", "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages", "apps.accounts.context_processors.auth_ui"]}}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATABASES = {"default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
AUTHENTICATION_BACKENDS = ["django.contrib.auth.backends.ModelBackend", "allauth.account.auth_backends.AuthenticationBackend"]
SITE_ID = 1
ACCOUNT_ADAPTER = "apps.accounts.adapters.TaskForgeAccountAdapter"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "username*", "password1*", "password2*"]
ACCOUNT_EMAIL_VERIFICATION = env("ACCOUNT_EMAIL_VERIFICATION", default="mandatory")
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_ADAPTER = "apps.accounts.adapters.TaskForgeSocialAdapter"
SOCIALACCOUNT_EMAIL_VERIFICATION = "mandatory"
SOCIALACCOUNT_PROVIDERS = {"google": {"APP": {"client_id": env("GOOGLE_CLIENT_ID", default=""), "secret": env("GOOGLE_CLIENT_SECRET", default=""), "key": ""}, "SCOPE": ["profile", "email"]}}
GOOGLE_LOGIN_ENABLED = bool(env("GOOGLE_CLIENT_ID", default="") and env("GOOGLE_CLIENT_SECRET", default=""))
MFA_ADAPTER = "apps.control.mfa_adapter.EncryptedMFAAdapter"
MFA_TOTP_ISSUER = "TaskForge"
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes", "webauthn"]
MFA_ENCRYPTION_KEY = env("MFA_ENCRYPTION_KEY", default="")
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "workspace_dashboard"
LOGOUT_REDIRECT_URL = "home"
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
if not DEBUG:
    if SECRET_KEY == "dev-only-change-me" or len(SECRET_KEY) < 32:
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured("Set a unique DJANGO_SECRET_KEY of at least 32 characters for production.")
    if not env("DATABASE_URL", default="").startswith(("postgres://", "postgresql://")):
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured("Set a PostgreSQL DATABASE_URL for production.")
    CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
    if env.bool("TRUST_PROXY_HTTPS", default=False):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
    DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
    DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend" if DEBUG else "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="TaskForge <noreply@example.com>")
PUBLIC_BASE_URL = env("PUBLIC_BASE_URL", default="")
AI_MODEL_PRICES = env.json("AI_MODEL_PRICES", default={})


LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "formatters": {"operations": {"()": "apps.core.observability.JsonFormatter"}},
    "handlers": {"operations": {"class": "logging.StreamHandler", "formatter": "operations"}},
    "loggers": {"taskforge.operations": {"handlers": ["operations"], "level": "INFO", "propagate": False}},
}

# Redact sensitive Google Drive callback query parameters.
LOGGING.setdefault("filters", {})[
    "drive_callback_redaction"
] = {
    "()": "apps.core.observability.DriveCallbackLogFilter",
}

LOGGING["handlers"]["drive_safe_server"] = {
    "class": "logging.StreamHandler",
    "filters": ["drive_callback_redaction"],
}

LOGGING["loggers"]["django.server"] = {
    "handlers": ["drive_safe_server"],
    "level": "INFO",
    "propagate": False,
}