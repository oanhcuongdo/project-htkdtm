import os

SECRET_KEY = os.environ.get("SUPERSET_SECRET_KEY", "hotel-bi-nhom10-65httt-superset-secret-key-2026")
SQLALCHEMY_DATABASE_URI = os.environ.get(
    "SQLALCHEMY_DATABASE_URI",
    "postgresql+psycopg2://superset:superset@postgres:5432/superset_meta",
)

# Bật chế độ nhúng Dashboard vào ứng dụng Web React (localhost & Vercel)
FEATURE_FLAGS = {
    "EMBEDDED_SUPERSET": True,
    "DASHBOARD_NATIVE_FILTERS": True,
    "DASHBOARD_CROSS_FILTERS": True,
    "ENABLE_TEMPLATE_PROCESSING": True,
}

# Cho phép người dùng xem trực tiếp Dashboard nhúng qua iframe mà không cần đăng nhập lại
PUBLIC_ROLE_LIKE = "Gamma"
GUEST_ROLE_NAME = "Gamma"

# Tắt X-Frame-Options / mở CSP frame-ancestors để Web React nhúng được iframe Superset
HTTP_HEADERS = {}
OVERRIDE_HTTP_HEADERS = {}
TALISMAN_ENABLED = False
ENABLE_CORS = True
CORS_OPTIONS = {
    "supports_credentials": True,
    "allow_headers": ["*"],
    "resources": ["*"],
    "origins": [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "https://hotel-bi-nhom10.vercel.app",
    ],
}

# Cho phép cookie phiên hoạt động mượt trong iframe cục bộ
SESSION_COOKIE_SAMESITE = "Lax"
WTF_CSRF_ENABLED = False
ROW_LIMIT = 5000
