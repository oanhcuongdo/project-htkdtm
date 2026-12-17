# Analytics batch ETL runbook

`src/worker/src/etl/analytics_batch.py` copies the supported PostgreSQL OLTP
sources into the `analytics` schema in one `REPEATABLE READ` transaction. The
ETL database role must be able to read the OLTP tables and write the
`analytics` schema. Apply backend Alembic migrations before the first run.

## Configure

Set `ANALYTICS_STUDENT_HASH_SECRET` to a private random secret of at least 32
bytes, managed outside PostgreSQL. Every output learner key is an HMAC-SHA256
pseudonym. Set `ANALYTICS_SOURCE_ENVIRONMENT` explicitly to `REAL`, `SANDBOX`,
or `DEMO`; the ETL never guesses environment from a payment method. The sample
`.env.example` uses `DEMO` for local development only.

## Run once or schedule

Run manually from the Compose stack:

```sh
docker compose run --rm worker python -m src.etl.analytics_batch --environment DEMO
```

Pass a stable UUID with `--batch-id` when retrying a batch manually. Reusing a
successful batch UUID is a no-op; a failed batch UUID can be retried. With
`worker-beat` running, Celery schedules the task every six hours. To trigger it
immediately, use `docker compose exec worker celery -A celery_app call
run_analytics_etl_batch`.

Each batch is serialized by a PostgreSQL advisory lock. Dimension and fact
rows use natural source keys and `ON CONFLICT ... DO UPDATE`. A successful run
reconciles completed payments and VND totals before committing. If a source
row, foreign key, constraint, or reconciliation check fails, all fact writes
and the in-transaction `RUNNING` record roll back; a separate transaction
records the batch as `failed` with a PII-free error summary. Logs include read,
insert, update, and reject counts and cash totals before and after loading.

## Source limitations

- The OLTP schema has no refund ledger, currency, or payment-environment field.
  The pipeline loads only successful `payments` as positive VND rows and never
  fabricates refunds. Net cash reconciliation therefore covers successful
  payment rows only.
- Learning sources record completion and quiz attempts, but no session duration.
  `learning_minutes` remains zero until the OLTP app emits duration events.
- Recommendation items are persisted before the UI confirms display. ETL rows
  keep `impression_count`, `click_count`, and `enrollment_count` at zero until
  corresponding events are captured; this avoids presenting unobserved items
  as impressions or clicks.
- The current fact schema requires a numeric recommendation score. A stored
  fallback item with a null score fails the batch rather than receiving a
  fabricated score.

Inspect a run with:

```sql
SELECT batch_uuid, started_at, finished_at, status,
       rows_read, rows_inserted, rows_updated, rows_rejected, error_summary
FROM analytics.etl_batch_logs
ORDER BY started_at DESC;
```
