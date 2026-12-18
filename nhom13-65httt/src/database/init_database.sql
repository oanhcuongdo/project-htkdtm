-- >>> SOURCE: schemas/01_staging.sql
-- ==========================================================
-- 01_staging.sql: Tạo các bảng tạm lưu dữ liệu thô (Staging Area)
-- Đề tài: Hệ thống Quản lý Tài chính Cá nhân Thông minh
-- Nhóm: nhom13-65httt
-- ==========================================================

-- Bảng 1: Lưu trữ email biến động số dư thô từ Gmail API / IMAP
CREATE TABLE IF NOT EXISTS stg_raw_emails (
    id BIGSERIAL PRIMARY KEY,
    message_id VARCHAR(255) UNIQUE NOT NULL,
    sender VARCHAR(255) NOT NULL,
    subject TEXT,
    body_html TEXT,
    body_text TEXT,
    received_at TIMESTAMP WITH TIME ZONE NOT NULL,
    parsed_status VARCHAR(50) DEFAULT 'PENDING', -- PENDING, PARSED, FAILED, PROCESSED
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Bảng 2: Lưu trữ từng dòng dữ liệu thô từ file sao kê CSV/PDF
CREATE TABLE IF NOT EXISTS stg_raw_statements (
    id BIGSERIAL PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(20) NOT NULL, -- CSV, PDF
    bank_name VARCHAR(100),
    row_number INT NOT NULL,
    raw_payload JSONB NOT NULL, -- Dữ liệu cả dòng dưới dạng JSON
    parsed_status VARCHAR(50) DEFAULT 'PENDING',
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Bảng 3: Lưu trữ ảnh biên lai và kết quả OCR từ Telegram Bot
CREATE TABLE IF NOT EXISTS stg_raw_receipts (
    id BIGSERIAL PRIMARY KEY,
    telegram_file_id VARCHAR(255) NOT NULL,
    telegram_chat_id BIGINT NOT NULL,
    image_url TEXT,
    ocr_raw_text TEXT,
    extracted_amount NUMERIC(15, 2),
    extracted_date TIMESTAMP WITH TIME ZONE,
    extracted_merchant VARCHAR(255),
    parsed_status VARCHAR(50) DEFAULT 'PENDING',
    etl_status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    etl_started_at TIMESTAMP WITH TIME ZONE,
    extracted_reference_code VARCHAR(100),
    extracted_sender_account_number VARCHAR(100),
    extracted_receiver_account_number VARCHAR(100),
    extracted_unassigned_account_number VARCHAR(100),
    extracted_sender_bank_name VARCHAR(100),
    extracted_receiver_bank_name VARCHAR(100),
    extracted_unassigned_bank_name VARCHAR(100),
    extracted_transaction_type VARCHAR(100),
    extracted_transaction_message TEXT,
    extracted_transaction_status VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Tạo chỉ mục tìm kiếm nhanh cho staging
CREATE INDEX IF NOT EXISTS idx_stg_emails_status ON stg_raw_emails(parsed_status);
CREATE INDEX IF NOT EXISTS idx_stg_statements_status ON stg_raw_statements(parsed_status);
CREATE INDEX IF NOT EXISTS idx_stg_receipts_status ON stg_raw_receipts(parsed_status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_stg_receipts_telegram_file ON stg_raw_receipts(telegram_file_id);

-- >>> SOURCE: schemas/02_warehouse_star_schema.sql
-- ==========================================================
-- 02_warehouse_star_schema.sql: Lược đồ hình sao (Star Schema)
-- Đề tài: Hệ thống Quản lý Tài chính Cá nhân Thông minh
-- Nhóm: nhom13-65httt
-- ==========================================================

-- 1. BẢNG CHIỀU THỜI GIAN (DIM_DATE)
CREATE TABLE IF NOT EXISTS dim_date (
    date_id INT PRIMARY KEY,                 -- Định dạng số nguyên YYYYMMDDHH, ví dụ: 2026112314
    full_date DATE NOT NULL,                 -- Ngày chuẩn (YYYY-MM-DD)
    year INT NOT NULL,                       -- Năm (2024, 2025, 2026...)
    quarter INT NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month INT NOT NULL CHECK (month BETWEEN 1 AND 12),
    day INT NOT NULL CHECK (day BETWEEN 1 AND 31),
    hour INT NOT NULL CHECK (hour BETWEEN 0 AND 23),
    day_of_week INT NOT NULL CHECK (day_of_week BETWEEN 1 AND 7), -- 1: Chủ Nhật, 2: Thứ Hai...
    day_name VARCHAR(20) NOT NULL,          -- Thứ Hai, Thứ Ba...
    is_weekend BOOLEAN NOT NULL DEFAULT FALSE
);

-- 2. BẢNG CHIỀU DANH MỤC THU/CHI (DIM_CATEGORY)
CREATE TABLE IF NOT EXISTS dim_category (
    category_id SERIAL PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL,     -- Ăn uống, Tiền nhà, Xăng xe, Mua sắm...
    parent_category VARCHAR(50) NOT NULL,    -- Thiết yếu (Needs), Linh hoạt (Wants), Tiết kiệm/Đầu tư (Savings), Thu nhập (Income)
    category_type VARCHAR(20) NOT NULL CHECK (category_type IN ('INCOME', 'EXPENSE')),
    monthly_budget NUMERIC(15, 2) DEFAULT 0, -- Hạn mức ngân sách đề ra trong tháng
    icon VARCHAR(50) DEFAULT 'tag',
    is_active BOOLEAN DEFAULT TRUE
);

-- 3. BẢNG CHIỀU TÀI KHOẢN & VÍ (DIM_ACCOUNT)
CREATE TABLE IF NOT EXISTS dim_account (
    account_id SERIAL PRIMARY KEY,
    account_name VARCHAR(100) NOT NULL,      -- Vietcombank Priority, MoMo Chính, Tiền mặt...
    bank_name VARCHAR(100) NOT NULL,         -- VCB, MBBank, Techcombank, MoMo, ZaloPay...
    account_number_mask VARCHAR(50),         -- Số tài khoản ẩn danh, ví dụ: '****9876'
    account_type VARCHAR(30) NOT NULL CHECK (account_type IN ('BANK', 'EWALLET', 'CASH', 'CREDIT')),
    currency VARCHAR(10) DEFAULT 'VND',
    is_active BOOLEAN DEFAULT TRUE
);

-- 4. BẢNG CHIỀU ĐƠN VỊ THỤ HƯỞNG (DIM_MERCHANT)
CREATE TABLE IF NOT EXISTS dim_merchant (
    merchant_id SERIAL PRIMARY KEY,
    merchant_name VARCHAR(150) NOT NULL,     -- Tên nhận diện: Shopee, Grab, Highlands Coffee...
    standard_name VARCHAR(150) NOT NULL,     -- Tên chuẩn hóa: CÔNG TY TNHH SHOPEE...
    default_category_id INT REFERENCES dim_category(category_id),
    website VARCHAR(255)
);

-- 5. BẢNG DỮ LIỆU FACT TRUNG TÂM (FACT_TRANSACTIONS)
CREATE TABLE IF NOT EXISTS fact_transactions (
    transaction_id BIGSERIAL PRIMARY KEY,
    date_id INT NOT NULL REFERENCES dim_date(date_id),
    category_id INT NOT NULL REFERENCES dim_category(category_id),
    account_id INT NOT NULL REFERENCES dim_account(account_id),
    merchant_id INT REFERENCES dim_merchant(merchant_id),
    amount NUMERIC(15, 2) NOT NULL,          -- Dương (>0) là Thu, Âm (<0) là Chi
    balance_after NUMERIC(15, 2),            -- Số dư lũy kế sau giao dịch (từ sao kê hoặc tính realtime từ mốc neo)
    balance_is_estimated BOOLEAN NOT NULL DEFAULT FALSE, -- TRUE nếu số dư được tự động tính tiếp từ mốc sao kê gần nhất
    direction VARCHAR(10) NOT NULL CHECK (direction IN ('INCOME', 'EXPENSE', 'TRANSFER')),
    raw_description TEXT NOT NULL,           -- Nội dung giao dịch gốc từ ngân hàng
    clean_description TEXT,                  -- Chuỗi tiếng Việt chuẩn sau khi lọc mã rác
    is_internal_transfer BOOLEAN DEFAULT FALSE, -- Cờ giao dịch chuyển tiền qua lại giữa các ví/tài khoản
    is_anomaly BOOLEAN DEFAULT FALSE,        -- Cờ cảnh báo bất thường do AI phát hiện
    anomaly_score NUMERIC(5, 4) DEFAULT 0.0, -- Điểm bất thường (0.0 đến 1.0)
    reference_code VARCHAR(100),             -- Mã giao dịch / Số FT của ngân hàng
    sender_account_number VARCHAR(100),
    receiver_account_number VARCHAR(100),
    unassigned_account_number VARCHAR(100),
    sender_bank_name VARCHAR(100),
    receiver_bank_name VARCHAR(100),
    unassigned_bank_name VARCHAR(100),
    transaction_type VARCHAR(100),
    transaction_message TEXT,
    transaction_status VARCHAR(50),
    source_type VARCHAR(20) NOT NULL CHECK (source_type IN ('EMAIL', 'CSV', 'PDF', 'TELEGRAM', 'MANUAL', 'OPEN_BANKING')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- CHỈ MỤC TỐI ƯU TRUY VẤN CHO APACHE SUPERSET
CREATE INDEX IF NOT EXISTS idx_fact_date ON fact_transactions(date_id);
CREATE INDEX IF NOT EXISTS idx_fact_category ON fact_transactions(category_id);
CREATE INDEX IF NOT EXISTS idx_fact_account ON fact_transactions(account_id);
CREATE INDEX IF NOT EXISTS idx_fact_merchant ON fact_transactions(merchant_id);
CREATE INDEX IF NOT EXISTS idx_fact_direction ON fact_transactions(direction);
CREATE INDEX IF NOT EXISTS idx_fact_anomaly ON fact_transactions(is_anomaly) WHERE is_anomaly = TRUE;
CREATE INDEX IF NOT EXISTS idx_fact_ref_code ON fact_transactions(reference_code);
CREATE INDEX IF NOT EXISTS idx_fact_dedup ON fact_transactions(account_id, amount, date_id);

-- >>> SOURCE: schemas/03_dedup_and_logs.sql
-- ==========================================================
-- 03_dedup_and_logs.sql: Bảng quản lý khử trùng và nhật ký AI
-- Đề tài: Hệ thống Quản lý Tài chính Cá nhân Thông minh
-- Nhóm: nhom13-65httt
-- ==========================================================

-- 1. BẢNG NHẬT KÝ KHỬ TRÙNG LẶP (LOG_DEDUP)
CREATE TABLE IF NOT EXISTS log_dedup (
    log_id BIGSERIAL PRIMARY KEY,
    master_transaction_id BIGINT NOT NULL,   -- ID bản ghi chính được giữ lại
    duplicate_record_id BIGINT NOT NULL,     -- ID bản ghi bị phát hiện trùng và loại bỏ
    applied_rule VARCHAR(50) NOT NULL,       -- EXACT_REF_CODE, FUZZY_TIME_AMOUNT_NAME
    similarity_score NUMERIC(5, 4) DEFAULT 1.0, -- Điểm tương đồng Jaro-Winkler hoặc Levenshtein
    reason TEXT NOT NULL,                    -- Diễn giải chi tiết lý do gộp dữ liệu
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 2. BẢNG LƯU TRỮ DỰ BÁO DÒNG TIỀN TỪ MÔ HÌNH AI (AI_SPENDING_FORECAST)
CREATE TABLE IF NOT EXISTS ai_spending_forecast (
    forecast_id BIGSERIAL PRIMARY KEY,
    forecast_date DATE NOT NULL,             -- Ngày được dự báo
    category_id INT REFERENCES dim_category(category_id), -- Dự báo theo từng danh mục hoặc NULL (tổng thể)
    predicted_amount NUMERIC(15, 2) NOT NULL,-- Chi tiêu dự báo (dương)
    lower_bound NUMERIC(15, 2) NOT NULL,     -- Khoảng tin cậy cận dưới 95%
    upper_bound NUMERIC(15, 2) NOT NULL,     -- Khoảng tin cậy cận trên 95%
    model_version VARCHAR(50) DEFAULT 'Prophet_v1.0',
    run_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. BẢNG THEO DÕI TIẾN TRÌNH VẬN HÀNH PIPELINE (PIPELINE_EXECUTION_LOGS)
CREATE TABLE IF NOT EXISTS pipeline_execution_logs (
    log_id BIGSERIAL PRIMARY KEY,
    pipeline_name VARCHAR(100) NOT NULL,     -- Ingestion_Email, Ingestion_Statement, AI_Forecast...
    status VARCHAR(30) NOT NULL,             -- SUCCESS, FAILED, RUNNING
    records_processed INT DEFAULT 0,
    records_failed INT DEFAULT 0,
    duration_seconds NUMERIC(8, 2),
    error_message TEXT,
    started_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX IF NOT EXISTS idx_log_dedup_master ON log_dedup(master_transaction_id);
CREATE INDEX IF NOT EXISTS idx_forecast_date ON ai_spending_forecast(forecast_date);
CREATE INDEX IF NOT EXISTS idx_pipeline_name_status ON pipeline_execution_logs(pipeline_name, status);

-- >>> SOURCE: schemas/05_multi_user_and_chat.sql
-- ==========================================================
-- 05_multi_user_and_chat.sql: Mở rộng Đa người dùng, Đối tác nhận tiền & Chat AI
-- Đề tài: Hệ thống Quản lý Tài chính Cá nhân Thông minh
-- Nhóm: nhom13-65httt
-- ==========================================================

-- 1. BẢNG NGƯỜI DÙNG (USERS)
CREATE TABLE IF NOT EXISTS users (
    user_id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Tạo tài khoản Demo mặc định (user_id = 1, mật khẩu: Demo@123 - hash tự đồng bộ khi backend khởi động)
INSERT INTO users (user_id, email, password_hash, full_name, is_active)
VALUES (1, 'demo@finance.local', 'PENDING_INIT', 'Tài khoản Demo (Nhóm 13)', TRUE)
ON CONFLICT (email) DO NOTHING;

SELECT setval('users_user_id_seq', GREATEST((SELECT COALESCE(MAX(user_id), 1) FROM users), 1));

-- 2. BẢNG CẤU HÌNH NGUỒN DỮ LIỆU NGÂN HÀNG THEO TỪNG NGƯỜI DÙNG
CREATE TABLE IF NOT EXISTS user_data_sources (
    source_id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    source_type VARCHAR(50) NOT NULL CHECK (source_type IN ('CSV_UPLOAD', 'EMAIL_IMAP', 'TELEGRAM_OCR', 'OPEN_BANKING_SEPAY')),
    display_name VARCHAR(150) NOT NULL,
    config_encrypted TEXT,
    is_enabled BOOLEAN DEFAULT TRUE,
    last_sync_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, source_type)
);

-- 3. BẢNG LỊCH SỬ HỘI THOẠI CHAT AI GEMINI
CREATE TABLE IF NOT EXISTS chat_messages (
    message_id BIGSERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    session_id VARCHAR(100) NOT NULL DEFAULT 'default',
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    structured_data JSONB,
    tools_used JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 4. BỔ SUNG CỘT CÔ LẬP NGƯỜI DÙNG (user_id) & ĐỐI TÁC NHẬN TIỀN (counterparty_*)
ALTER TABLE fact_transactions
    ADD COLUMN IF NOT EXISTS user_id INT NOT NULL DEFAULT 1 REFERENCES users(user_id),
    ADD COLUMN IF NOT EXISTS counterparty_name VARCHAR(200),
    ADD COLUMN IF NOT EXISTS counterparty_account_mask VARCHAR(50),
    ADD COLUMN IF NOT EXISTS counterparty_bank VARCHAR(100);

ALTER TABLE dim_account
    ADD COLUMN IF NOT EXISTS user_id INT NOT NULL DEFAULT 1 REFERENCES users(user_id);

ALTER TABLE dim_category
    ADD COLUMN IF NOT EXISTS user_id INT REFERENCES users(user_id) ON DELETE CASCADE;

ALTER TABLE ai_spending_forecast
    ADD COLUMN IF NOT EXISTS user_id INT NOT NULL DEFAULT 1 REFERENCES users(user_id);

ALTER TABLE log_dedup
    ADD COLUMN IF NOT EXISTS user_id INT NOT NULL DEFAULT 1 REFERENCES users(user_id);

-- 5. CHỈ MỤC TỐI ƯU TRUY VẤN ĐA NGƯỜI DÙNG & TOP ĐỐI TÁC NHẬN TIỀN
CREATE INDEX IF NOT EXISTS idx_fact_user_date ON fact_transactions(user_id, date_id);
CREATE INDEX IF NOT EXISTS idx_fact_user_counterparty ON fact_transactions(user_id, counterparty_name);
CREATE INDEX IF NOT EXISTS idx_account_user ON dim_account(user_id);
CREATE INDEX IF NOT EXISTS idx_fact_user_account_amount_created
    ON fact_transactions(user_id, account_id, (ABS(amount)), created_at);
CREATE INDEX IF NOT EXISTS idx_forecast_user_date ON ai_spending_forecast(user_id, forecast_date);
CREATE INDEX IF NOT EXISTS idx_chat_user_created ON chat_messages(user_id, created_at DESC);

-- 6. BẢNG QUY TẮC HỌC TỪ NGƯỜI DÙNG (HUMAN-IN-THE-LOOP / PERSONAL RULE ENGINE)
CREATE TABLE IF NOT EXISTS user_category_rules (
    rule_id BIGSERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    match_field VARCHAR(30) NOT NULL CHECK (match_field IN ('COUNTERPARTY', 'DESCRIPTION', 'ANY')),
    match_pattern VARCHAR(200) NOT NULL,
    normalized_pattern VARCHAR(200) NOT NULL,
    direction VARCHAR(10) CHECK (direction IN ('INCOME', 'EXPENSE', 'TRANSFER')),
    category_id INT NOT NULL REFERENCES dim_category(category_id) ON DELETE CASCADE,
    priority INT NOT NULL DEFAULT 100,
    hit_count INT NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_user_category_rules_key
    ON user_category_rules (user_id, match_field, normalized_pattern, COALESCE(direction, 'ALL'));

CREATE INDEX IF NOT EXISTS idx_user_category_rules_lookup
    ON user_category_rules (user_id, is_active, priority DESC);

-- 7. BẢNG MỤC TIÊU TIẾT KIỆM & LỊCH SỬ NẠP/RÚT QUỸ (SAVINGS GOALS)
CREATE TABLE IF NOT EXISTS savings_goals (
    goal_id BIGSERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    goal_name VARCHAR(150) NOT NULL,
    target_amount NUMERIC(15, 2) NOT NULL CHECK (target_amount > 0),
    current_amount NUMERIC(15, 2) NOT NULL DEFAULT 0 CHECK (current_amount >= 0),
    target_date DATE,
    linked_account_id INT REFERENCES dim_account(account_id) ON DELETE SET NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'COMPLETED', 'PAUSED')),
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS goal_contributions (
    contribution_id BIGSERIAL PRIMARY KEY,
    goal_id BIGINT NOT NULL REFERENCES savings_goals(goal_id) ON DELETE CASCADE,
    user_id INT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    amount NUMERIC(15, 2) NOT NULL CHECK (amount <> 0),
    note VARCHAR(255),
    contributed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_savings_goals_user_status ON savings_goals(user_id, status);
CREATE INDEX IF NOT EXISTS idx_goal_contributions_goal_time ON goal_contributions(goal_id, contributed_at DESC);
CREATE INDEX IF NOT EXISTS idx_goal_contributions_user ON goal_contributions(user_id);

-- >>> SOURCE: schemas/04_semantic_views.sql
-- ==========================================================
-- 04_semantic_views.sql: Tầng ngữ nghĩa phục vụ trực tiếp Apache Superset (Multi-Tenant RLS)
-- Đề tài: Hệ thống Quản lý Tài chính Cá nhân Thông minh
-- Nhóm: nhom13-65httt
-- Toàn bộ 8 Semantic Views đều cung cấp cột user_id để Superset Embedded RLS lọc cô lập tuyệt đối.
-- ==========================================================

DROP VIEW IF EXISTS vw_burn_rate_gauge CASCADE;
DROP VIEW IF EXISTS vw_ai_forecast_combined CASCADE;
DROP VIEW IF EXISTS vw_cashflow_sankey CASCADE;
DROP VIEW IF EXISTS vw_anomaly_feed CASCADE;
DROP VIEW IF EXISTS vw_spending_heatmap CASCADE;
DROP VIEW IF EXISTS vw_category_budget_monitoring CASCADE;
DROP VIEW IF EXISTS vw_monthly_savings_rate CASCADE;
DROP VIEW IF EXISTS vw_clean_transactions CASCADE;

-- VIEW 1: Dữ liệu giao dịch sạch hoàn chỉnh (Loại trừ chuyển tiền nội bộ)
CREATE VIEW vw_clean_transactions AS
SELECT
    f.transaction_id,
    f.user_id,
    f.amount,
    ABS(f.amount) AS abs_amount,
    f.direction,
    f.raw_description,
    COALESCE(f.clean_description, f.raw_description) AS clean_description,
    COALESCE(NULLIF(TRIM(f.counterparty_name), ''), m.merchant_name, 'Khác / Cá nhân') AS counterparty_name,
    COALESCE(NULLIF(TRIM(f.counterparty_account_mask), ''), 'N/A') AS counterparty_account_mask,
    COALESCE(NULLIF(TRIM(f.counterparty_bank), ''), '') AS counterparty_bank,
    f.is_anomaly,
    f.anomaly_score,
    f.reference_code,
    f.source_type,
    f.created_at,
    -- Thuộc tính thời gian
    d.date_id,
    d.full_date,
    d.year,
    d.quarter,
    d.month,
    d.day,
    d.hour,
    d.day_of_week,
    d.day_name,
    d.is_weekend,
    -- Thuộc tính danh mục
    c.category_id,
    c.category_name,
    c.parent_category,
    c.category_type,
    c.monthly_budget,
    -- Thuộc tính tài khoản
    a.account_id,
    a.account_name,
    a.bank_name,
    a.account_type,
    -- Thuộc tính merchant
    m.merchant_id,
    COALESCE(m.merchant_name, 'Khác / Cá nhân') AS merchant_name
FROM fact_transactions f
JOIN dim_date d ON f.date_id = d.date_id
JOIN dim_category c ON f.category_id = c.category_id
JOIN dim_account a ON f.account_id = a.account_id
LEFT JOIN dim_merchant m ON f.merchant_id = m.merchant_id
WHERE f.is_internal_transfer = FALSE;

-- VIEW 2: Chỉ số Tỷ lệ Tiết kiệm ròng theo tháng & từng user_id (Net Savings Rate - Câu hỏi 1)
CREATE VIEW vw_monthly_savings_rate AS
SELECT
    user_id,
    year,
    month,
    TO_DATE(CONCAT(year, '-', LPAD(month::TEXT, 2, '0'), '-01'), 'YYYY-MM-DD') AS report_month,
    SUM(CASE WHEN direction = 'INCOME' THEN amount ELSE 0 END) AS total_income,
    SUM(CASE WHEN direction = 'EXPENSE' THEN abs_amount ELSE 0 END) AS total_expense,
    (SUM(CASE WHEN direction = 'INCOME' THEN amount ELSE 0 END) -
     SUM(CASE WHEN direction = 'EXPENSE' THEN abs_amount ELSE 0 END)) AS net_savings,
    ROUND(
        (SUM(CASE WHEN direction = 'INCOME' THEN amount ELSE 0 END) - SUM(CASE WHEN direction = 'EXPENSE' THEN abs_amount ELSE 0 END)) * 100.0 /
        NULLIF(SUM(CASE WHEN direction = 'INCOME' THEN amount ELSE 0 END), 0), 2
    ) AS net_savings_rate_pct
FROM vw_clean_transactions
GROUP BY user_id, year, month;

-- VIEW 3: Giám sát Ngân sách vượt trần theo danh mục & từng user_id (Budget Monitoring - Câu hỏi 2)
CREATE VIEW vw_category_budget_monitoring AS
SELECT
    user_id,
    year,
    month,
    TO_DATE(CONCAT(year, '-', LPAD(month::TEXT, 2, '0'), '-01'), 'YYYY-MM-DD') AS report_month,
    parent_category,
    category_name,
    monthly_budget,
    SUM(abs_amount) AS actual_spent,
    (SUM(abs_amount) - monthly_budget) AS over_budget_amount,
    ROUND((SUM(abs_amount) - monthly_budget) * 100.0 / NULLIF(monthly_budget, 0), 2) AS over_budget_pct,
    CASE
        WHEN SUM(abs_amount) > monthly_budget THEN TRUE
        ELSE FALSE
    END AS is_over_budget
FROM vw_clean_transactions
WHERE direction = 'EXPENSE'
GROUP BY user_id, year, month, parent_category, category_name, monthly_budget;

-- VIEW 4: Bản đồ nhiệt chi tiêu theo Khung giờ, Thứ & từng user_id (Heatmap - Câu hỏi 3)
CREATE VIEW vw_spending_heatmap AS
SELECT
    user_id,
    day_name,
    day_of_week,
    CASE day_of_week
        WHEN 2 THEN 1
        WHEN 3 THEN 2
        WHEN 4 THEN 3
        WHEN 5 THEN 4
        WHEN 6 THEN 5
        WHEN 7 THEN 6
        ELSE 7
    END AS iso_day_of_week,
    CASE day_of_week
        WHEN 2 THEN '1. Thứ Hai'
        WHEN 3 THEN '2. Thứ Ba'
        WHEN 4 THEN '3. Thứ Tư'
        WHEN 5 THEN '4. Thứ Năm'
        WHEN 6 THEN '5. Thứ Sáu'
        WHEN 7 THEN '6. Thứ Bảy'
        ELSE '7. Chủ Nhật'
    END AS day_label,
    hour,
    LPAD(hour::TEXT, 2, '0') || 'h' AS hour_label,
    is_weekend,
    COUNT(transaction_id) AS transaction_count,
    SUM(abs_amount) AS total_spending,
    ROUND(AVG(abs_amount), 0) AS avg_spending_per_trans
FROM vw_clean_transactions
WHERE direction = 'EXPENSE'
GROUP BY user_id, day_name, day_of_week, hour, is_weekend;

-- VIEW 5: Danh sách giao dịch bất thường AI cảnh báo theo từng user_id (Anomalies - Câu hỏi 5)
CREATE VIEW vw_anomaly_feed AS
SELECT
    user_id,
    transaction_id,
    full_date,
    day_name,
    hour,
    account_name,
    category_name,
    merchant_name,
    amount,
    abs_amount,
    clean_description,
    anomaly_score,
    source_type,
    reference_code
FROM vw_clean_transactions
WHERE is_anomaly = TRUE;

-- VIEW 6: Luồng tiền Sankey Diagram theo từng user_id (Thu nhập -> Quỹ chi tiêu & Tiết kiệm)
CREATE VIEW vw_cashflow_sankey AS
SELECT
    user_id,
    category_name AS source,
    'Tổng Thu Nhập' AS target,
    SUM(amount) AS value
FROM vw_clean_transactions
WHERE direction = 'INCOME'
GROUP BY user_id, category_name

UNION ALL

SELECT
    user_id,
    'Tổng Thu Nhập' AS source,
    parent_category AS target,
    SUM(abs_amount) AS value
FROM vw_clean_transactions
WHERE direction = 'EXPENSE'
GROUP BY user_id, parent_category

UNION ALL

SELECT
    user_id,
    parent_category AS source,
    category_name AS target,
    SUM(abs_amount) AS value
FROM vw_clean_transactions
WHERE direction = 'EXPENSE'
GROUP BY user_id, parent_category, category_name;

-- VIEW 7: Chuỗi thời gian kết hợp Chi tiêu thực tế + Dự báo AI 30 ngày theo từng user_id (Dashboard 3)
CREATE VIEW vw_ai_forecast_combined AS
SELECT
    user_id,
    full_date AS record_date,
    SUM(abs_amount) AS actual_spending,
    NULL::NUMERIC(15,2) AS predicted_spending,
    NULL::NUMERIC(15,2) AS lower_bound,
    NULL::NUMERIC(15,2) AS upper_bound,
    'Thực tế' AS series_type
FROM vw_clean_transactions
WHERE direction = 'EXPENSE'
GROUP BY user_id, full_date

UNION ALL

SELECT
    user_id,
    forecast_date AS record_date,
    NULL::NUMERIC(15,2) AS actual_spending,
    predicted_amount AS predicted_spending,
    lower_bound,
    upper_bound,
    'Dự báo AI (30 ngày)' AS series_type
FROM ai_spending_forecast;

-- VIEW 8: Chỉ số Tốc độ đốt ngân sách & Dự phóng số dư tháng gần nhất riêng cho từng user_id (Gauge Chart)
CREATE VIEW vw_burn_rate_gauge AS
WITH ranked_months AS (
    SELECT
        user_id,
        year,
        month,
        MAX(day) AS days_elapsed,
        ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY year DESC, month DESC) AS rn
    FROM vw_clean_transactions
    GROUP BY user_id, year, month
),
latest_month AS (
    SELECT user_id, year, month, days_elapsed
    FROM ranked_months
    WHERE rn = 1
),
mtd AS (
    SELECT
        lm.user_id,
        lm.year,
        lm.month,
        lm.days_elapsed,
        COALESCE(SUM(CASE WHEN v.direction = 'INCOME' THEN v.amount ELSE 0 END), 0) AS mtd_income,
        COALESCE(SUM(CASE WHEN v.direction = 'EXPENSE' THEN v.abs_amount ELSE 0 END), 0) AS mtd_expense
    FROM latest_month lm
    JOIN vw_clean_transactions v
      ON v.user_id = lm.user_id AND v.year = lm.year AND v.month = lm.month
    GROUP BY lm.user_id, lm.year, lm.month, lm.days_elapsed
),
budget AS (
    SELECT
        u.user_id,
        COALESCE(SUM(c.monthly_budget), 0) AS total_monthly_budget
    FROM users u
    LEFT JOIN dim_category c
      ON c.category_type = 'EXPENSE'
     AND c.is_active = TRUE
     AND (c.user_id IS NULL OR c.user_id = u.user_id)
    GROUP BY u.user_id
),
fc AS (
    SELECT
        f.user_id,
        COALESCE(SUM(f.predicted_amount), 0) AS total_30d_forecast,
        COALESCE(SUM(
            CASE
                WHEN EXTRACT(YEAR FROM f.forecast_date) = lm.year
                 AND EXTRACT(MONTH FROM f.forecast_date) = lm.month
                 AND EXTRACT(DAY FROM f.forecast_date) > lm.days_elapsed
                THEN f.predicted_amount ELSE 0
            END
        ), 0) AS remaining_month_forecast
    FROM ai_spending_forecast f
    JOIN latest_month lm ON lm.user_id = f.user_id
    GROUP BY f.user_id
),
anom AS (
    SELECT user_id, COUNT(*) AS total_anomalies
    FROM vw_anomaly_feed
    GROUP BY user_id
)
SELECT
    m.user_id,
    TO_DATE(CONCAT(m.year, '-', LPAD(m.month::TEXT, 2, '0'), '-01'), 'YYYY-MM-DD') AS report_month,
    m.year,
    m.month,
    m.days_elapsed,
    m.mtd_income,
    m.mtd_expense,
    b.total_monthly_budget,
    ROUND(m.mtd_expense * 100.0 / NULLIF(b.total_monthly_budget, 0), 2) AS budget_utilization_pct,
    ROUND((m.mtd_income - m.mtd_expense) * 100.0 / NULLIF(m.mtd_income, 0), 2) AS mtd_savings_rate_pct,
    ROUND(m.mtd_expense + COALESCE(f.remaining_month_forecast, 0), 0) AS projected_eom_expense,
    ROUND(m.mtd_income - (m.mtd_expense + COALESCE(f.remaining_month_forecast, 0)), 0) AS projected_eom_balance,
    ROUND(COALESCE(f.total_30d_forecast, 0), 0) AS total_30d_forecast,
    COALESCE(a.total_anomalies, 0) AS total_anomalies
FROM mtd m
JOIN budget b ON b.user_id = m.user_id
LEFT JOIN fc f ON f.user_id = m.user_id
LEFT JOIN anom a ON a.user_id = m.user_id;

-- >>> SOURCE: seeds/01_seed_master_data.sql
-- ==========================================================
-- 01_seed_master_data.sql: Khởi tạo dữ liệu nền tảng (Master Data)
-- Đề tài: Hệ thống Quản lý Tài chính Cá nhân Thông minh
-- Nhóm: nhom13-65httt
-- ==========================================================

-- 1. NẠP DỮ LIỆU TÀI KHOẢN & VÍ ĐIỆN TỬ (DIM_ACCOUNT)
INSERT INTO dim_account (account_id, account_name, bank_name, account_number_mask, account_type, currency, is_active)
VALUES 
    (1, 'Vietcombank Digibank (Chính)', 'VCB', '****1234', 'BANK', 'VND', TRUE),
    (2, 'MB Bank Quân Đội (Lương)', 'MBBank', '****5678', 'BANK', 'VND', TRUE),
    (3, 'Ví Điện Tử MoMo', 'MoMo', '****9999', 'EWALLET', 'VND', TRUE),
    (4, 'Tiền mặt cá nhân', 'CASH', 'N/A', 'CASH', 'VND', TRUE)
ON CONFLICT (account_id) DO NOTHING;

-- Đồng bộ lại sequence của account_id
SELECT setval('dim_account_account_id_seq', (SELECT MAX(account_id) FROM dim_account));

-- 2. NẠP CÂY DANH MỤC THU / CHI VÀ HẠN MỨC NGÂN SÁCH (DIM_CATEGORY)
INSERT INTO dim_category (category_id, category_name, parent_category, category_type, monthly_budget, icon, is_active)
VALUES 
    -- Nhóm Thiết yếu (Needs)
    (1, 'Ăn uống & Cà phê', 'Thiết yếu', 'EXPENSE', 4000000, 'utensils', TRUE),
    (2, 'Tiền thuê nhà & Phòng trọ', 'Thiết yếu', 'EXPENSE', 3500000, 'home', TRUE),
    (3, 'Điện nước & Internet', 'Thiết yếu', 'EXPENSE', 800000, 'bolt', TRUE),
    (4, 'Xăng xe & Đi lại', 'Thiết yếu', 'EXPENSE', 600000, 'gas-pump', TRUE),
    (5, 'Chăm sóc sức khỏe & Y tế', 'Thiết yếu', 'EXPENSE', 500000, 'medkit', TRUE),

    -- Nhóm Linh hoạt (Wants)
    (6, 'Mua sắm & Đồ dùng', 'Linh hoạt', 'EXPENSE', 1500000, 'shopping-bag', TRUE),
    (7, 'Giải trí & Phim ảnh', 'Linh hoạt', 'EXPENSE', 800000, 'film', TRUE),
    (8, 'Gặp gỡ bạn bè & Tiệc tùng', 'Linh hoạt', 'EXPENSE', 1200000, 'beer', TRUE),
    (9, 'Du lịch & Nghỉ dưỡng', 'Linh hoạt', 'EXPENSE', 1000000, 'plane', TRUE),

    -- Nhóm Tiết kiệm & Đầu tư (Savings)
    (10, 'Quỹ tiết kiệm dự phòng', 'Tiết kiệm / Đầu tư', 'EXPENSE', 2000000, 'piggy-bank', TRUE),
    (11, 'Chứng khoán & Tích lũy', 'Tiết kiệm / Đầu tư', 'EXPENSE', 1500000, 'chart-line', TRUE),

    -- Nhóm Thu nhập (Income)
    (12, 'Lương cố định hàng tháng', 'Thu nhập', 'INCOME', 0, 'money-bill-wave', TRUE),
    (13, 'Thưởng & Thu nhập ngoài (Freelance)', 'Thu nhập', 'INCOME', 0, 'gift', TRUE),
    (14, 'Lãi tiền gửi & Cổ tức', 'Thu nhập', 'INCOME', 0, 'hand-holding-usd', TRUE),

    -- Chuyển tiền nội bộ (Loại trừ khi tính thu/chi thực tế)
    (15, 'Chuyển tiền nội bộ giữa các ví', 'Khác', 'EXPENSE', 0, 'exchange-alt', TRUE)
ON CONFLICT (category_id) DO NOTHING;

SELECT setval('dim_category_category_id_seq', (SELECT MAX(category_id) FROM dim_category));

-- 3. NẠP DANH SÁCH ĐƠN VỊ THỤ HƯỞNG PHỔ BIẾN (DIM_MERCHANT)
INSERT INTO dim_merchant (merchant_id, merchant_name, standard_name, default_category_id, website)
VALUES 
    (1, 'Shopee', 'CÔNG TY TNHH SHOPEE', 6, 'https://shopee.vn'),
    (2, 'Lazada', 'CÔNG TY TNHH RECESS', 6, 'https://lazada.vn'),
    (3, 'Grab', 'CÔNG TY TNHH GRAB (VIỆT NAM)', 4, 'https://grab.com'),
    (4, 'Highlands Coffee', 'CÔNG TY CỔ PHẦN DỊCH VỤ CÀ PHÊ CAO NGUYÊN', 1, 'https://highlandscoffee.com.vn'),
    (5, 'Phúc Long Coffee & Tea', 'CÔNG TY CỔ PHẦN PHÚC LONG HERITAGE', 1, 'https://phuclong.com.vn'),
    (6, 'WinMart / WinMart+', 'CÔNG TY CỔ PHẦN DỊCH VỤ THƯƠNG MẠI TỔNG HỢP WINCOMMERCE', 1, 'https://winmart.vn'),
    (7, 'CGV Cinemas', 'CÔNG TY TNHH CJ CGV VIỆT NAM', 7, 'https://cgv.vn'),
    (8, 'Chủ nhà trọ (Bác Hùng)', 'Thanh toán tiền nhà định kỳ', 2, NULL),
    (9, 'Điện lực EVN', 'TỔNG CÔNG TY ĐIỆN LỰC TP HÀ NỘI', 3, 'https://evn.com.vn'),
    (10, 'Công ty Công nghệ Alpha (Nhà tuyển dụng)', 'CÔNG TY CỔ PHẦN CÔNG NGHỆ ALPHA (Trả lương)', 12, NULL)
ON CONFLICT (merchant_id) DO NOTHING;

SELECT setval('dim_merchant_merchant_id_seq', (SELECT MAX(merchant_id) FROM dim_merchant));

-- 4. TỰ ĐỘNG SINH TOÀN BỘ 8.760 GIỜ TRONG NĂM 2026 CHO BẢNG DIM_DATE
INSERT INTO dim_date (date_id, full_date, year, quarter, month, day, hour, day_of_week, day_name, is_weekend)
SELECT 
    (TO_CHAR(d, 'YYYYMMDD') || LPAD(EXTRACT(HOUR FROM d)::TEXT, 2, '0'))::INT AS date_id,
    d::DATE AS full_date,
    EXTRACT(YEAR FROM d)::INT AS year,
    EXTRACT(QUARTER FROM d)::INT AS quarter,
    EXTRACT(MONTH FROM d)::INT AS month,
    EXTRACT(DAY FROM d)::INT AS day,
    EXTRACT(HOUR FROM d)::INT AS hour,
    -- PostgreSQL: Sunday is 0 or 7, map 1: Sunday -> 7: Saturday
    EXTRACT(DOW FROM d)::INT + 1 AS day_of_week,
    CASE EXTRACT(DOW FROM d)::INT
        WHEN 0 THEN 'Chủ Nhật'
        WHEN 1 THEN 'Thứ Hai'
        WHEN 2 THEN 'Thứ Ba'
        WHEN 3 THEN 'Thứ Tư'
        WHEN 4 THEN 'Thứ Năm'
        WHEN 5 THEN 'Thứ Sáu'
        WHEN 6 THEN 'Thứ Bảy'
    END AS day_name,
    CASE WHEN EXTRACT(DOW FROM d)::INT IN (0, 6) THEN TRUE ELSE FALSE END AS is_weekend
FROM generate_series('2026-01-01 00:00:00'::TIMESTAMP, '2026-12-31 23:00:00'::TIMESTAMP, '1 hour'::INTERVAL) AS d
ON CONFLICT (date_id) DO NOTHING;
