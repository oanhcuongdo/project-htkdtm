-- ==========================================================
-- Migration: 20261217_custom_categories.sql
-- Mở rộng bảng dim_category hỗ trợ danh mục cá nhân theo từng user_id:
--   user_id IS NULL  : Danh mục mặc định hệ thống (1..15)
--   user_id = <uid>  : Danh mục tùy chỉnh riêng của người dùng <uid>
-- ==========================================================

ALTER TABLE dim_category
    ADD COLUMN IF NOT EXISTS user_id INT REFERENCES users(user_id) ON DELETE CASCADE;

CREATE INDEX IF NOT EXISTS idx_dim_category_user_active
    ON dim_category(user_id, is_active);

-- Đồng bộ sequence tránh xung đột ID khi tạo danh mục mới
SELECT setval('dim_category_category_id_seq', GREATEST((SELECT COALESCE(MAX(category_id), 15) FROM dim_category), 15));
