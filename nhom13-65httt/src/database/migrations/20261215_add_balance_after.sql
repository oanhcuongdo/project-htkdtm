-- Bổ sung cột số dư lũy kế sau giao dịch (trích xuất từ sao kê CSV/Excel/PDF ngân hàng)
ALTER TABLE fact_transactions
    ADD COLUMN IF NOT EXISTS balance_after NUMERIC(15, 2);
