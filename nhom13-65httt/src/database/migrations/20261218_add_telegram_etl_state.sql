-- Add retryable ETL state to Telegram receipt staging on existing databases.
ALTER TABLE stg_raw_receipts
    ADD COLUMN IF NOT EXISTS etl_status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    ADD COLUMN IF NOT EXISTS etl_started_at TIMESTAMP WITH TIME ZONE;
