# Superset BI deployment

The Superset service is in the optional `bi` Compose profile. Apply the
application and analytics migrations first so the dashboard views exist, then
start Superset:

```sh
docker compose --profile tools run --rm migrate
docker compose --profile bi up -d --build superset
docker compose --profile bi ps
docker compose --profile bi logs -f analytics-grants superset
```

`superset` waits for `analytics-grants`. That one-shot service creates or
reconciles the `analytics_ro` login, removes stale role memberships, grants
`CONNECT` to the application database, `USAGE` on `analytics`, and `SELECT` on
analytics tables/views. It adds default `SELECT` privileges for future
analytics tables created by `DB_USER`. It revokes direct table access in
`public`, removes the PostgreSQL 14 default `CREATE` privilege on the `public`
schema, and verifies that the account has no table write privileges or
membership in another role. Any failed permission check stops Superset startup.

Superset imports the D1, D2, and D3 bundle on startup. Its Analytics datasource
uses the separate `ANALYTICS_RO_PASSWORD`, connects as `analytics_ro`, and
disables SQL Lab exposure, DML, CTAS, CVAS, and CSV upload. The service binds to
`127.0.0.1` by default. Set `SUPERSET_SECRET_KEY`, `SUPERSET_ADMIN_PASSWORD`,
and `ANALYTICS_RO_PASSWORD` to distinct random values in `src/.env`.

The dashboards read only `analytics` views. Those views include the
`REAL`/`SANDBOX`/`DEMO` provenance label and `refreshed_at` timestamp, and
aggregate learner data without exposing learner identifiers. The PostgreSQL
role guard also checks that the D1 view is readable and no table write
privilege exists in application or analytics schemas.

The grants service waits up to five minutes for the D3 BI view that marks the
analytics migrations as ready, then exits with a migration hint if it is still
missing. Set `ANALYTICS_SCHEMA_WAIT_ATTEMPTS` only when a slower migration
environment needs a different timeout.

Superset metadata is stored in its persistent `superset_home` volume. Back up
that volume along with PostgreSQL if dashboard metadata or local authentication
must survive host replacement.
