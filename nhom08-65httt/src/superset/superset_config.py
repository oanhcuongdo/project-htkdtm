import os
from urllib.parse import quote_plus

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

_meta_user = quote_plus(os.environ.get("SUPERSET_META_USER", "superset_meta"))
_meta_password = quote_plus(os.environ["SUPERSET_META_PASSWORD"])
_meta_host = os.environ.get("SUPERSET_META_HOST", "db")
_meta_port = os.environ.get("SUPERSET_META_PORT", "5432")
_meta_db = os.environ.get("SUPERSET_META_DB", "superset_meta")

SQLALCHEMY_DATABASE_URI = (
    f"postgresql+psycopg2://{_meta_user}:{_meta_password}@{_meta_host}:{_meta_port}/{_meta_db}"
)

# Keep HTTP session cookies usable on localhost or private team LAN without TLS.
TALISMAN_ENABLED = False
WTF_CSRF_ENABLED = True
FEATURE_FLAGS = {"ENABLE_TEMPLATE_PROCESSING": True}
SESSION_COOKIE_SECURE = False
ENABLE_PROXY_FIX = True
