import os


SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

_default_cors_origins = [
    "https://learninghubs.tech",
    "https://www.learninghubs.tech",
    "http://localhost:13000",
    "http://localhost:3000",
]
_extra_cors_origins = [
    origin.strip()
    for origin in os.environ.get("SUPERSET_CORS_ORIGINS", "").split(",")
    if origin.strip()
]

# Metadata DB: Postgres in production (Heroku disk is ephemeral), SQLite locally.
_meta_uri = os.environ.get("SUPERSET_METADATA_DATABASE_URI", "")
if _meta_uri.startswith("postgres://"):
    _meta_uri = _meta_uri.replace("postgres://", "postgresql+psycopg2://", 1)
elif _meta_uri.startswith("postgresql://"):
    _meta_uri = _meta_uri.replace("postgresql://", "postgresql+psycopg2://", 1)
SQLALCHEMY_DATABASE_URI = (
    _meta_uri or "sqlite:////app/superset_home/superset.db?check_same_thread=false"
)

ROW_LIMIT = 5000
BABEL_DEFAULT_LOCALE = "vi"
LANGUAGES = {
    "vi": {"flag": "vn", "name": "Tiếng Việt"},
    "en": {"flag": "us", "name": "English"},
}
WTF_CSRF_ENABLED = True

# ── Admin-only embedding (guest tokens issued by the SmartEdu backend) ──
FEATURE_FLAGS = {"EMBEDDED_SUPERSET": True}
GUEST_ROLE_NAME = "Gamma"
GUEST_TOKEN_JWT_SECRET = os.environ.get("SUPERSET_GUEST_TOKEN_SECRET", SECRET_KEY)
GUEST_TOKEN_JWT_ALGO = "HS256"
GUEST_TOKEN_HEADER_NAME = "X-GuestToken"
GUEST_TOKEN_JWT_EXP_SECONDS = 600
TALISMAN_ENABLED = False
ENABLE_CORS = True
CORS_OPTIONS = {
    "supports_credentials": True,
    "allow_headers": ["*"],
    "resources": ["*"],
    "origins": list(dict.fromkeys([*_default_cors_origins, *_extra_cors_origins])),
}
OVERRIDE_HTTP_HEADERS = {"X-Frame-Options": "ALLOWALL"}
SESSION_COOKIE_SECURE = os.environ.get("SUPERSET_COOKIE_SECURE", "false").lower() == "true"
SESSION_COOKIE_SAMESITE = "None" if SESSION_COOKIE_SECURE else "Lax"
ENABLE_PROXY_FIX = os.environ.get("SUPERSET_ENABLE_PROXY_FIX", "false").lower() == "true"
