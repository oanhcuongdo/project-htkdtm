-- ==========================================================
-- Migration: 20261217_add_balance_is_estimated.sql
-- Bổ sung cờ balance_is_estimated để phân biệt:
--   FALSE: Mốc số dư gốc từ sao kê ngân hàng / API có lũy kế / người dùng chốt mốc
--   TRUE : Số dư lũy kế tự động tính theo thời gian thực khi SePay / Email / OCR kéo GD mới
-- ==========================================================

ALTER TABLE fact_transactions
    ADD COLUMN IF NOT EXISTS balance_is_estimated BOOLEAN NOT NULL DEFAULT FALSE;
