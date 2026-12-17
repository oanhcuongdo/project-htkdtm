#!/bin/sh
set -eu

# Heroku injects $PORT; keep 8088 locally. Low-memory tuning for Eco (512MB).
export SUPERSET_PORT="${PORT:-${SUPERSET_PORT:-8088}}"
export SERVER_WORKER_AMOUNT="${SERVER_WORKER_AMOUNT:-1}"
export SERVER_THREADS_AMOUNT="${SERVER_THREADS_AMOUNT:-4}"

# On Heroku the web dyno must bind $PORT within 60s, so the heavy one-time setup
# is run via `heroku run` and then web starts with SKIP_BOOTSTRAP=1.
if [ "${SKIP_BOOTSTRAP:-0}" != "1" ]; then
    superset db upgrade

    # Idempotent: create-admin fails if the user already exists (Postgres metadata).
    superset fab create-admin \
        --username "$SUPERSET_ADMIN_USER" \
        --firstname Analytics \
        --lastname Admin \
        --email "$SUPERSET_ADMIN_EMAIL" \
        --password "$SUPERSET_ADMIN_PASSWORD" || echo "admin already exists"

    superset init
    superset set-database-uri \
        --database_name Analytics \
        --uri "$SUPERSET_ANALYTICS_DATABASE_URI"

    bundle="$(mktemp /tmp/smartedu-bi.XXXXXX)"
    trap 'rm -f "$bundle"' EXIT
    python /app/build_bi_dashboard_bundle.py "$bundle"
    superset import-dashboards \
        --path "$bundle" \
        --username "$SUPERSET_ADMIN_USER"
    rm -f "$bundle"
    trap - EXIT

    if [ "${BOOTSTRAP_ONLY:-0}" = "1" ]; then
        echo "Bootstrap finished."
        exit 0
    fi
fi

exec /app/docker/entrypoints/run-server.sh
