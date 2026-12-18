-- ==========================================================
-- Migration: 20261216_add_open_banking_source.sql
-- Mở rộng CHECK constraint cho nguồn Open Banking API (SePay)
-- trên bảng fact_transactions và user_data_sources.
-- ==========================================================

DO $$
DECLARE
    con_name TEXT;
BEGIN
    -- 1. Cập nhật CHECK constraint cho fact_transactions.source_type
    FOR con_name IN
        SELECT conname
        FROM pg_constraint
        WHERE conrelid = 'fact_transactions'::regclass
          AND contype = 'c'
          AND pg_get_constraintdef(oid) ILIKE '%source_type%'
    LOOP
        EXECUTE format('ALTER TABLE fact_transactions DROP CONSTRAINT IF EXISTS %I', con_name);
    END LOOP;

    ALTER TABLE fact_transactions
        ADD CONSTRAINT fact_transactions_source_type_check
        CHECK (source_type IN ('EMAIL', 'CSV', 'PDF', 'TELEGRAM', 'MANUAL', 'OPEN_BANKING'));

    -- 2. Cập nhật CHECK constraint cho user_data_sources.source_type
    FOR con_name IN
        SELECT conname
        FROM pg_constraint
        WHERE conrelid = 'user_data_sources'::regclass
          AND contype = 'c'
          AND pg_get_constraintdef(oid) ILIKE '%source_type%'
    LOOP
        EXECUTE format('ALTER TABLE user_data_sources DROP CONSTRAINT IF EXISTS %I', con_name);
    END LOOP;

    ALTER TABLE user_data_sources
        ADD CONSTRAINT user_data_sources_source_type_check
        CHECK (source_type IN ('CSV_UPLOAD', 'EMAIL_IMAP', 'TELEGRAM_OCR', 'OPEN_BANKING_SEPAY'));
END $$;
