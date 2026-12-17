# Cấu hình cho phép nhúng trực tiếp Apache Superset Dashboard vào Web App Streamlit (iframe)
TALISMAN_ENABLED = False
ENABLE_CORS = True
CORS_OPTIONS = {
    "supports_credentials": True,
    "allow_headers": ["*"],
    "resources": ["*"],
    "origins": ["http://localhost:8501", "http://127.0.0.1:8501"],
}
HTTP_HEADERS = {"X-Frame-Options": "ALLOWALL"}

# Cho phép xem Dashboard công khai (read-only) trong iframe mà không bắt đăng nhập lại
PUBLIC_ROLE_LIKE = "Gamma"
WTF_CSRF_ENABLED = False
SESSION_COOKIE_SAMESITE = "Lax"

FEATURE_FLAGS = {
    "EMBEDDED_SUPERSET": True,
    "DASHBOARD_NATIVE_FILTERS": True,
}
