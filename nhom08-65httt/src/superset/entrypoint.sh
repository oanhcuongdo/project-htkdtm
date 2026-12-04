#!/bin/sh
set -eu

superset db upgrade
superset init

if [ -n "${SUPERSET_ADMIN_USERNAME:-}" ] && [ -n "${SUPERSET_ADMIN_PASSWORD:-}" ]; then
  python - <<'PY'
import os
from superset.app import create_app

username = os.environ["SUPERSET_ADMIN_USERNAME"]
password = os.environ["SUPERSET_ADMIN_PASSWORD"]
email = os.environ.get("SUPERSET_ADMIN_EMAIL") or f"{username}@cafeflow.local"

flask_app = create_app()
with flask_app.app_context():
    sm = flask_app.appbuilder.sm
    if sm.find_user(username=username) is None:
        admin_role = sm.find_role("Admin")
        sm.add_user(
            username=username,
            first_name="CafeFlow",
            last_name="Admin",
            email=email,
            role=admin_role,
            password=password,
        )
        print(f"Created Superset admin user '{username}'.")
    else:
        print(f"Superset admin user '{username}' already exists; skipping creation.")
PY
fi

python /app/bootstrap_bi.py

exec gunicorn \
  --bind "0.0.0.0:8088" \
  --workers 2 \
  --worker-class gthread \
  --threads 4 \
  --timeout 120 \
  "superset.app:create_app()"
