-- ==========================================================
-- Migration: 20261217_hitl_personal_rules.sql
-- Tạo bảng quy tắc phân loại cá nhân học từ chỉnh sửa người dùng
-- (Human-in-the-Loop / Personal Rule Engine), cô lập theo user_id.
-- ==========================================================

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
