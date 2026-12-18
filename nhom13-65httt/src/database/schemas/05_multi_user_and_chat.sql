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
