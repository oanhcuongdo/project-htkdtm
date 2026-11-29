#!/bin/sh
set -eu

attempt=0
max_attempts="${ANALYTICS_SCHEMA_WAIT_ATTEMPTS:-60}"
until [ "$(psql -X -tA -c "SELECT to_regnamespace('analytics') IS NOT NULL")" = "t" ]; do
    echo "Waiting for analytics schema migration..."

while :; do
    schema_ready="$(psql -X -tA -v ON_ERROR_STOP=1 \
        -c "SELECT to_regclass('analytics.v_bi_d3_ndcg_at_5') IS NOT NULL")"
    if [ "$schema_ready" = "t" ]; then
        break
    fi
    attempt=$((attempt + 1))
    if [ "$attempt" -ge "$max_attempts" ]; then
        echo "Timed out waiting for analytics.v_bi_d3_ndcg_at_5; apply backend migrations before starting Superset." >&2
        exit 1
    fi
    echo "Waiting for the BI migrations to create analytics.v_bi_d3_ndcg_at_5..."
    sleep 5
done

psql -X -v ON_ERROR_STOP=1 \
    -v "analytics_ro_password=$ANALYTICS_RO_PASSWORD" \
    -v "database_name=$POSTGRES_DB" \
    -v "db_owner=$POSTGRES_USER" \
    -f "${ANALYTICS_READONLY_SQL:-/scripts/analytics_readonly.sql}"
