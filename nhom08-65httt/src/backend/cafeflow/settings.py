import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.environ.get("DJANGO_DEBUG") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
CAFEFLOW_CIVICRM_ENABLED = os.environ.get("CAFEFLOW_CIVICRM_ENABLED") == "1"
CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED = os.environ.get("CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED") == "1"
CAFEFLOW_GIACAPHE_ARTICLE_HIGHLIGHTS_ENABLED = os.environ.get("CAFEFLOW_GIACAPHE_ARTICLE_HIGHLIGHTS_ENABLED") == "1"
CAFEFLOW_ASSISTANT_ENABLED = os.environ.get("CAFEFLOW_ASSISTANT_ENABLED") == "1"
CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS = os.environ.get("CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS")
CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS = os.environ.get("CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS")
CIVICRM_API_BASE_URL = os.environ.get("CIVICRM_API_BASE_URL", "")
CIVICRM_PUBLIC_BASE_URL = os.environ.get("CIVICRM_PUBLIC_BASE_URL", "")
CIVICRM_API_TOKEN = os.environ.get("CIVICRM_API_TOKEN", "")
CIVICRM_TIMEOUT_SECONDS = os.environ.get("CIVICRM_TIMEOUT_SECONDS", "8")
CAFEFLOW_BI_BASE_URL = os.environ.get("CAFEFLOW_BI_BASE_URL", "")
CAFEFLOW_BI_DASHBOARD_URL = os.environ.get("CAFEFLOW_BI_DASHBOARD_URL", "")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.admin",
    "taggit",
    "modelcluster",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "rest_framework",
    "market",
    "accounts",
    "procurement",
    "alerts",
    "crm_integration",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
]
ROOT_URLCONF = "cafeflow.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "cafeflow.assistant_views.assistant_context",
        "cafeflow.context_processors.user_role_context",
    ]},
}]
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.environ.get("POSTGRES_DB", "cafeflow"),
    "USER": os.environ.get("POSTGRES_USER", "cafeflow"),
    "PASSWORD": os.environ["POSTGRES_PASSWORD"],
    "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
    "PORT": os.environ.get("POSTGRES_PORT", "5432"),
}}
# The real and demo previews share a loopback hostname but use different databases.
_preview_cookie_scope = {
    "cafeflow_unified": "real",
    "cafeflow_procurement_demo": "demo",
}.get(DATABASES["default"]["NAME"])
if _preview_cookie_scope:
    SESSION_COOKIE_NAME = f"cafeflow_{_preview_cookie_scope}_sessionid"
    CSRF_COOKIE_NAME = f"cafeflow_{_preview_cookie_scope}_csrftoken"

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static", BASE_DIR.parent / "frontend"]
MEDIA_URL = "/media/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "overview"
LOGOUT_REDIRECT_URL = "overview"
WAGTAIL_SITE_NAME = "CafeFlow Market BI"
WAGTAILADMIN_BASE_URL = os.environ.get("WAGTAILADMIN_BASE_URL", "http://localhost:8000")
