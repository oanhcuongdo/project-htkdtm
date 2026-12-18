"""Cau hinh Apache Superset 4.0.2 cho KilnScope — bat che do nhung (Embedded BI SDK)."""

import os

SECRET_KEY = os.environ.get(
    "SUPERSET_SECRET_KEY",
    "kilnscope-nhom06-65httt-secret-key-change-me",
)

# Dung PostgreSQL cho metadata cua Apache Superset (khong dung SQLite)
SQLALCHEMY_DATABASE_URI = os.environ.get(
    "SUPERSET_METADATA_DB_URI",
    "postgresql+psycopg2://postgres:20032005@host.docker.internal:5432/superset_meta",
)

# Bat Embedded Superset SDK (Guest Token + iframe)
FEATURE_FLAGS = {
    "EMBEDDED_SUPERSET": True,
    "DASHBOARD_NATIVE_FILTERS": True,
    "DASHBOARD_CROSS_FILTERS": True,
    "ENABLE_TEMPLATE_PROCESSING": True,
}

# Quyen cho Guest Token (Gamma da co quyen xem Dashboard & truy van Dataset)
GUEST_ROLE_NAME = "Gamma"
GUEST_TOKEN_JWT_SECRET = os.environ.get(
    "SUPERSET_GUEST_TOKEN_JWT_SECRET",
    "kilnscope-guest-token-secret-key-nhom06-65httt",
)
GUEST_TOKEN_JWT_ALGO = "HS256"
GUEST_TOKEN_HEADER_NAME = "X-GuestToken"
GUEST_TOKEN_JWT_EXP_SECONDS = 3600  # 1 gio

# Cho phep nhung iframe tu React Frontend (localhost:5173)
TALISMAN_ENABLED = False
CONTENT_SECURITY_POLICY_WARNING = False
HTTP_HEADERS = {}
OVERRIDE_HTTP_HEADERS = {
    "X-Frame-Options": "ALLOWALL",
}

# Bat CORS cho React Frontend & FastAPI Backend
ENABLE_CORS = True
CORS_OPTIONS = {
    "supports_credentials": True,
    "allow_headers": ["*"],
    "resources": ["*"],
    "origins": [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
}

# Giam thieu loi cookie/CSRF khi nhung cuc bo qua HTTP localhost
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = False
WTF_CSRF_ENABLED = False
