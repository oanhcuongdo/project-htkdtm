-- Run once on databases initialized before structured receipt fields were added.
ALTER TABLE stg_raw_receipts
    ADD COLUMN IF NOT EXISTS extracted_reference_code VARCHAR(100),
    ADD COLUMN IF NOT EXISTS extracted_sender_account_number VARCHAR(100),
    ADD COLUMN IF NOT EXISTS extracted_receiver_account_number VARCHAR(100),
    ADD COLUMN IF NOT EXISTS extracted_unassigned_account_number VARCHAR(100),
    ADD COLUMN IF NOT EXISTS extracted_sender_bank_name VARCHAR(100),
    ADD COLUMN IF NOT EXISTS extracted_receiver_bank_name VARCHAR(100),
    ADD COLUMN IF NOT EXISTS extracted_unassigned_bank_name VARCHAR(100),
    ADD COLUMN IF NOT EXISTS extracted_transaction_type VARCHAR(100),
    ADD COLUMN IF NOT EXISTS extracted_transaction_message TEXT,
    ADD COLUMN IF NOT EXISTS extracted_transaction_status VARCHAR(50);

ALTER TABLE fact_transactions
    ADD COLUMN IF NOT EXISTS sender_account_number VARCHAR(100),
    ADD COLUMN IF NOT EXISTS receiver_account_number VARCHAR(100),
    ADD COLUMN IF NOT EXISTS unassigned_account_number VARCHAR(100),
    ADD COLUMN IF NOT EXISTS sender_bank_name VARCHAR(100),
    ADD COLUMN IF NOT EXISTS receiver_bank_name VARCHAR(100),
    ADD COLUMN IF NOT EXISTS unassigned_bank_name VARCHAR(100),
    ADD COLUMN IF NOT EXISTS transaction_type VARCHAR(100),
    ADD COLUMN IF NOT EXISTS transaction_message TEXT,
    ADD COLUMN IF NOT EXISTS transaction_status VARCHAR(50);
