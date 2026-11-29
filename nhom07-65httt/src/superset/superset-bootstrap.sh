#!/bin/sh
set -eu

superset db upgrade

admin_marker=/app/superset_home/.admin-created
if [ ! -f "$admin_marker" ]; then
    superset fab create-admin \
        --username "$SUPERSET_ADMIN_USER" \
        --firstname Analytics \
        --lastname Admin \
        --email "$SUPERSET_ADMIN_EMAIL" \
        --password "$SUPERSET_ADMIN_PASSWORD"
    touch "$admin_marker"
fi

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

exec /app/docker/entrypoints/run-server.sh
