-- ============================================================================
-- NỀN TẢNG ĐÀO TẠO THÔNG MINH SMARTERDU / LEARNING HUB - NHÓM 07 (65HTTT)
-- MODULE 9: THIẾT KẾ & TẠO STAR SCHEMA (DATA WAREHOUSE)
-- SCHEMA: analytics (Tách biệt hoàn toàn với OLTP nghiệp vụ)
-- Phụ trách: Nguyễn Văn Tiến (AI Gợi ý & Data Warehouse / BI)
-- ============================================================================
-- 
-- NGUYÊN TẮC THIẾT KẾ:
-- 1. Tách biệt hoàn toàn schema `analytics` khỏi schema OLTP (`public`).
-- 2. Bảo mật PII: DimStudent chỉ lưu student_hash (HMAC/SHA256) và privacy cohort,
--    không lưu tên, email, mật khẩu hay thông tin định danh trực tiếp.
-- 3. Định nghĩa grain rõ ràng cho từng Fact table:
--    - FactCashTransaction:     1 dòng = 1 khoản thu hoặc hoàn tiền theo dòng đơn/giao dịch.
--    - FactEnrollment:          1 dòng = 1 ghi danh vào 1 khóa học.
--    - FactLearningDaily:       1 dòng = 1 học viên x 1 ghi danh/khóa học x 1 ngày hoạt động.
--    - FactRecommendationEvent: 1 dòng = 1 recommendation item hiển thị trong một request gợi ý.
-- 4. QUY TẮC BẢO TOÀN DOANH THU & CHỐNG NHÂN ĐÔI (ANTI-CHASM TRAP):
--    - FactEnrollment và FactLearningDaily TUYỆT ĐỐI KHÔNG chứa measure doanh thu/số tiền.
--    - TUYỆT ĐỐI KHÔNG join trực tiếp FactCashTransaction với FactLearningDaily
--      hoặc FactRecommendationEvent ở mức grain chi tiết.
--    - Nếu cần phân tích chéo tài chính và học tập, PHẢI tổng hợp từng Fact riêng biệt
--      thông qua CTE/subquery ở grain conformed dimension (DimCourse, DimDate) trước khi ghép.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS analytics;

-- ----------------------------------------------------------------------------
-- 1. DIMENSION: DimDate (analytics.dim_date)
-- Grain: 1 ngày lịch chuẩn hóa (Date dimension dùng chung toàn bộ các Fact)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.dim_date (
    date_key INT PRIMARY KEY,                       -- YYYYMMDD (ví dụ: 20261129)
    calendar_date DATE NOT NULL UNIQUE,
    day_of_month INT NOT NULL,                     -- 1 - 31
    day_of_week INT NOT NULL,                      -- 1 (Thứ 2) - 7 (Chủ nhật)
    day_name VARCHAR(16) NOT NULL,                 -- Monday, Tuesday...
    day_of_year INT NOT NULL,                      -- 1 - 366
    week_of_year INT NOT NULL,                     -- 1 - 53
    month_number INT NOT NULL,                     -- 1 - 12
    month_name VARCHAR(16) NOT NULL,               -- January, February...
    quarter_number INT NOT NULL,                   -- 1 - 4
    year_number INT NOT NULL,                      -- 2025, 2026...
    is_weekend BOOLEAN NOT NULL,                   -- TRUE nếu là Thứ 7 / Chủ nhật
    is_month_end BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT ck_dim_date_key_range CHECK (date_key BETWEEN 20000101 AND 20991231)
);

CREATE INDEX IF NOT EXISTS idx_dim_date_calendar ON analytics.dim_date (calendar_date);
CREATE INDEX IF NOT EXISTS idx_dim_date_year_month ON analytics.dim_date (year_number, month_number);

-- ----------------------------------------------------------------------------
-- 2. DIMENSION: DimStudent (analytics.dim_student)
-- Grain: 1 học viên duy nhất - ẨN DANH PII HOÀN TOÀN
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.dim_student (
    student_key BIGSERIAL PRIMARY KEY,
    student_hash VARCHAR(64) NOT NULL UNIQUE,      -- SHA-256 / HMAC băm từ OLTP user_id (không thể đảo ngược)
    privacy_cohort VARCHAR(64) NULL,               -- Nhóm phân tích (ví dụ: 'k65_httt', 'cohort_2026_q4')
    registration_date_key INT NULL REFERENCES analytics.dim_date(date_key),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dim_student_cohort ON analytics.dim_student (privacy_cohort);

-- ----------------------------------------------------------------------------
-- 3. DIMENSION: DimCourse (analytics.dim_course)
-- Grain: 1 khóa học (hỗ trợ SCD Type 2 theo phiên bản hiệu lực)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.dim_course (
    course_key BIGSERIAL PRIMARY KEY,
    course_natural_key VARCHAR(128) NOT NULL,      -- ID khóa học từ OLTP hoặc mã crawl gốc
    title VARCHAR(255) NOT NULL,
    offer_type VARCHAR(32) NOT NULL DEFAULT 'INTERNAL', -- 'INTERNAL' hoặc 'EXTERNAL_REFERENCE'
    approval_status VARCHAR(32) NOT NULL DEFAULT 'approved', -- 'draft', 'pending_review', 'approved', 'rejected'
    source_name VARCHAR(64) NOT NULL DEFAULT 'SmartEdu', -- 'SmartEdu', 'Udemy', 'Coursera'...
    provider VARCHAR(64) NULL,
    level VARCHAR(32) NULL,                        -- 'BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'ALL_LEVELS'
    language VARCHAR(16) NULL,                     -- 'vi', 'en'...
    price_amount_minor BIGINT NULL,                -- Giá niêm yết tính theo minor unit (đồng VND)
    duration_minutes INT NULL,
    required_hours_per_week NUMERIC(5, 2) NULL,
    effective_from TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    effective_to TIMESTAMPTZ NULL,
    is_current BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT ck_dim_course_offer_type CHECK (offer_type IN ('INTERNAL', 'EXTERNAL_REFERENCE')),
    CONSTRAINT ck_dim_course_approval CHECK (approval_status IN ('draft', 'pending_review', 'approved', 'rejected')),
    CONSTRAINT ck_dim_course_level CHECK (level IS NULL OR level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'ALL_LEVELS')),
    CONSTRAINT uq_dim_course_version UNIQUE (course_natural_key, effective_from)
);

CREATE INDEX IF NOT EXISTS idx_dim_course_natural_current ON analytics.dim_course (course_natural_key, is_current);
CREATE INDEX IF NOT EXISTS idx_dim_course_source_approval ON analytics.dim_course (source_name, approval_status);

-- ----------------------------------------------------------------------------
-- 4. DIMENSION: DimCategory (analytics.dim_category)
-- Grain: 1 danh mục khóa học trong cây phân cấp taxonomy
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.dim_category (
    category_key BIGSERIAL PRIMARY KEY,
    category_natural_key VARCHAR(128) NOT NULL UNIQUE,
    category_name VARCHAR(128) NOT NULL,
    category_slug VARCHAR(128) NULL,
    parent_category_key BIGINT NULL REFERENCES analytics.dim_category(category_key),
    category_level INT NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_dim_category_parent ON analytics.dim_category (parent_category_key);

-- ----------------------------------------------------------------------------
-- 5. DIMENSION: DimModel (analytics.dim_model)
-- Grain: 1 cấu hình / phiên bản mô hình gợi ý AI
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.dim_model (
    model_key BIGSERIAL PRIMARY KEY,
    model_name VARCHAR(32) NOT NULL,               -- 'M0', 'M1', 'M2', 'PopularityFallback'
    model_version VARCHAR(128) NOT NULL,           -- e.g. 'm0-tfidf-v1.0', 'm2-hybrid-v1.0'
    embedding_model_version VARCHAR(128) NULL,     -- e.g. 'paraphrase-multilingual-MiniLM-L12-v2'
    score_scale VARCHAR(32) NOT NULL DEFAULT '0-100', -- '0-100' hoặc '0-1'
    description TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_dim_model_name_version UNIQUE (model_name, model_version)
);

-- ----------------------------------------------------------------------------
-- 6. DIMENSION: DimDatasetVersion (analytics.dim_dataset_version)
-- Grain: 1 phiên bản bộ dữ liệu khóa học đã phát hành (Release)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.dim_dataset_version (
    dataset_version_key BIGSERIAL PRIMARY KEY,
    version VARCHAR(128) NOT NULL UNIQUE,          -- e.g. 'dataset-2026-11-01'
    schema_version VARCHAR(32) NOT NULL DEFAULT '1.0',
    status VARCHAR(32) NOT NULL DEFAULT 'published', -- 'draft', 'published', 'retired'
    record_count INT NOT NULL DEFAULT 0,
    published_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_dim_dataset_version_status CHECK (status IN ('draft', 'published', 'retired'))
);

-- ----------------------------------------------------------------------------
-- 7. BRIDGE TABLE: BridgeCourseCategory (analytics.bridge_course_category)
-- Grain: 1 cặp Khóa học - Danh mục (giải quyết quan hệ nhiều - nhiều không gây nhân Fact)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.bridge_course_category (
    course_key BIGINT NOT NULL REFERENCES analytics.dim_course(course_key) ON DELETE CASCADE,
    category_key BIGINT NOT NULL REFERENCES analytics.dim_category(category_key) ON DELETE CASCADE,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (course_key, category_key)
);

CREATE INDEX IF NOT EXISTS idx_bridge_course_cat_category ON analytics.bridge_course_category (category_key);

-- ============================================================================
-- 8. FACT 1: FactCashTransaction (analytics.fact_cash_transaction)
-- Grain: ĐÚNG 1 KHOẢN THU HOẶC HOÀN TIỀN GẮN VỚI 1 DÒNG ĐƠN HÀNG / GIAO DỊCH
-- Thu dương (+), hoàn tiền âm (-), đơn vị tính: Minor Unit (VND)
-- ============================================================================
CREATE TABLE IF NOT EXISTS analytics.fact_cash_transaction (
    cash_transaction_key BIGSERIAL PRIMARY KEY,
    date_key INT NOT NULL REFERENCES analytics.dim_date(date_key),
    student_key BIGINT NOT NULL REFERENCES analytics.dim_student(student_key),
    course_key BIGINT NOT NULL REFERENCES analytics.dim_course(course_key),
    source_transaction_line_key VARCHAR(128) NOT NULL UNIQUE, -- Khóa nguồn duy nhất để UPSERT idempotent
    transaction_type VARCHAR(32) NOT NULL,                    -- 'PAYMENT' (thu) hoặc 'REFUND' (hoàn)
    signed_amount_minor BIGINT NOT NULL,                      -- Thu: > 0, Hoàn tiền: < 0
    currency_code VARCHAR(3) NOT NULL DEFAULT 'VND',
    environment VARCHAR(16) NOT NULL DEFAULT 'SANDBOX',       -- 'REAL', 'SANDBOX', 'DEMO'
    payment_method VARCHAR(32) NULL,                          -- 'MOCK', 'VNPAY', 'MOMO'
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_fact_cash_type CHECK (transaction_type IN ('PAYMENT', 'REFUND')),
    CONSTRAINT ck_fact_cash_amount_sign CHECK (
        (transaction_type = 'PAYMENT' AND signed_amount_minor > 0) OR
        (transaction_type = 'REFUND' AND signed_amount_minor < 0)
    ),
    CONSTRAINT ck_fact_cash_env CHECK (environment IN ('REAL', 'SANDBOX', 'DEMO'))
);

CREATE INDEX IF NOT EXISTS idx_fact_cash_date ON analytics.fact_cash_transaction (date_key);
CREATE INDEX IF NOT EXISTS idx_fact_cash_course ON analytics.fact_cash_transaction (course_key);
CREATE INDEX IF NOT EXISTS idx_fact_cash_student ON analytics.fact_cash_transaction (student_key);
CREATE INDEX IF NOT EXISTS idx_fact_cash_env ON analytics.fact_cash_transaction (environment);

-- ============================================================================
-- 9. FACT 2: FactEnrollment (analytics.fact_enrollment)
-- Grain: ĐÚNG 1 LƯỢT GHI DANH VÀO 1 KHÓA HỌC
-- TUYỆT ĐỐI KHÔNG CHỨA MEASURE DOANH THU ĐỂ TRÁNH NHÂN ĐÔI DOANH THU
-- ============================================================================
CREATE TABLE IF NOT EXISTS analytics.fact_enrollment (
    enrollment_fact_key BIGSERIAL PRIMARY KEY,
    date_key INT NOT NULL REFERENCES analytics.dim_date(date_key), -- Ngày học viên ghi danh
    student_key BIGINT NOT NULL REFERENCES analytics.dim_student(student_key),
    course_key BIGINT NOT NULL REFERENCES analytics.dim_course(course_key),
    completed_date_key INT NULL REFERENCES analytics.dim_date(date_key), -- Ngày hoàn thành (nếu có)
    source_enrollment_key VARCHAR(128) NOT NULL UNIQUE,        -- OLTP enrollments.id để UPSERT idempotent
    enrollment_status VARCHAR(32) NOT NULL DEFAULT 'active',   -- 'active', 'completed', 'cancelled'
    progress_pct NUMERIC(5, 2) NOT NULL DEFAULT 0.0,
    enrolled_count INT NOT NULL DEFAULT 1,                     -- Luôn = 1 để cộng dồn số lượng ghi danh
    environment VARCHAR(16) NOT NULL DEFAULT 'SANDBOX',        -- 'REAL', 'SANDBOX', 'DEMO'
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_fact_enrollment_count CHECK (enrolled_count = 1),
    CONSTRAINT ck_fact_enrollment_progress CHECK (progress_pct BETWEEN 0.0 AND 100.0),
    CONSTRAINT ck_fact_enrollment_status CHECK (enrollment_status IN ('active', 'completed', 'cancelled')),
    CONSTRAINT ck_fact_enrollment_env CHECK (environment IN ('REAL', 'SANDBOX', 'DEMO'))
);

CREATE INDEX IF NOT EXISTS idx_fact_enrollment_date ON analytics.fact_enrollment (date_key);
CREATE INDEX IF NOT EXISTS idx_fact_enrollment_course ON analytics.fact_enrollment (course_key);
CREATE INDEX IF NOT EXISTS idx_fact_enrollment_student ON analytics.fact_enrollment (student_key);
CREATE INDEX IF NOT EXISTS idx_fact_enrollment_status ON analytics.fact_enrollment (enrollment_status);

-- ============================================================================
-- 10. FACT 3: FactLearningDaily (analytics.fact_learning_daily)
-- Grain: ĐÚNG 1 HỌC VIÊN x 1 GHI DANH/KHÓA HỌC x 1 NGÀY HOẠT ĐỘNG
-- Đo lường hành vi học tập theo ngày. KHÔNG CHỨA DOANH THU.
-- ============================================================================
CREATE TABLE IF NOT EXISTS analytics.fact_learning_daily (
    learning_daily_key BIGSERIAL PRIMARY KEY,
    date_key INT NOT NULL REFERENCES analytics.dim_date(date_key), -- Ngày phát sinh hoạt động
    student_key BIGINT NOT NULL REFERENCES analytics.dim_student(student_key),
    course_key BIGINT NOT NULL REFERENCES analytics.dim_course(course_key),
    source_enrollment_key VARCHAR(128) NOT NULL,               -- Khóa ghi danh liên kết
    learning_minutes NUMERIC(8, 2) NOT NULL DEFAULT 0.0,       -- Số phút học hợp lệ trong ngày
    lessons_completed INT NOT NULL DEFAULT 0,                  -- Số bài học hoàn thành trong ngày
    materials_completed INT NOT NULL DEFAULT 0,                -- Số tài liệu đã xem/học trong ngày
    quiz_attempt_count INT NOT NULL DEFAULT 0,                 -- Số lần làm quiz trong ngày
    quiz_score_sum NUMERIC(10, 2) NOT NULL DEFAULT 0.0,        -- Tử số tổng điểm quiz để tính điểm TB có trọng số
    quiz_score_count INT NOT NULL DEFAULT 0,                   -- Mẫu số số lượt nộp quiz có tính điểm
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_fact_learning_minutes CHECK (learning_minutes >= 0),
    CONSTRAINT ck_fact_learning_lessons CHECK (lessons_completed >= 0),
    CONSTRAINT ck_fact_learning_materials CHECK (materials_completed >= 0),
    CONSTRAINT ck_fact_learning_quiz_counts CHECK (quiz_attempt_count >= 0 AND quiz_score_count >= 0),
    CONSTRAINT ck_fact_learning_quiz_scores CHECK (quiz_score_sum >= 0),
    CONSTRAINT uq_fact_learning_grain UNIQUE (source_enrollment_key, date_key) -- Grain duy nhất để UPSERT
);

CREATE INDEX IF NOT EXISTS idx_fact_learning_date ON analytics.fact_learning_daily (date_key);
CREATE INDEX IF NOT EXISTS idx_fact_learning_course ON analytics.fact_learning_daily (course_key);
CREATE INDEX IF NOT EXISTS idx_fact_learning_student ON analytics.fact_learning_daily (student_key);

-- ============================================================================
-- 11. FACT 4: FactRecommendationEvent (analytics.fact_recommendation_event)
-- Grain: ĐÚNG 1 LƯỢT GỢI Ý - KHÓA HỌC HIỂN THỊ TRONG 1 REQUEST / RUN
-- Đo lường hiệu quả mô hình gợi ý AI (Impression, CTR, Attribution Conversion).
-- ============================================================================
CREATE TABLE IF NOT EXISTS analytics.fact_recommendation_event (
    recommendation_event_key BIGSERIAL PRIMARY KEY,
    date_key INT NOT NULL REFERENCES analytics.dim_date(date_key), -- Ngày thực hiện gợi ý
    student_key BIGINT NOT NULL REFERENCES analytics.dim_student(student_key),
    course_key BIGINT NOT NULL REFERENCES analytics.dim_course(course_key),
    model_key BIGINT NOT NULL REFERENCES analytics.dim_model(model_key),
    dataset_version_key BIGINT NULL REFERENCES analytics.dim_dataset_version(dataset_version_key),
    source_recommendation_item_key VARCHAR(128) NOT NULL UNIQUE, -- ID duy nhất của item để UPSERT idempotent
    request_id VARCHAR(64) NOT NULL,                           -- ID request gợi ý
    rank_position INT NOT NULL,                                -- Thứ hạng trong Top-K (1, 2, 3...)
    score NUMERIC(8, 4) NOT NULL,                              -- Tổng điểm gợi ý
    score_scale VARCHAR(32) NOT NULL DEFAULT '0-100',          -- Thang điểm ('0-100' hoặc '0-1')
    score_component_s NUMERIC(6, 4) NULL,                      -- Điểm khớp ngữ nghĩa S (0..1)
    score_component_g NUMERIC(6, 4) NULL,                      -- Điểm độ bao phủ kỹ năng G (0..1)
    score_component_l NUMERIC(6, 4) NULL,                      -- Điểm phù hợp cấp độ L (0..1)
    impression_count INT NOT NULL DEFAULT 1,                   -- Đánh dấu item đã hiển thị (0 hoặc 1)
    click_count INT NOT NULL DEFAULT 0,                        -- 1 nếu học viên click vào khóa
    enrollment_count INT NOT NULL DEFAULT 0,                   -- 1 nếu ghi danh sau gợi ý (attribution)
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_fact_rec_rank CHECK (rank_position >= 1),
    CONSTRAINT ck_fact_rec_impression CHECK (impression_count IN (0, 1)),
    CONSTRAINT ck_fact_rec_click CHECK (click_count IN (0, 1)),
    CONSTRAINT ck_fact_rec_enrollment CHECK (enrollment_count IN (0, 1)),
    CONSTRAINT ck_fact_rec_components CHECK (
        (score_component_s IS NULL OR score_component_s BETWEEN 0.0 AND 1.0) AND
        (score_component_g IS NULL OR score_component_g BETWEEN 0.0 AND 1.0) AND
        (score_component_l IS NULL OR score_component_l BETWEEN 0.0 AND 1.0)
    )
);

CREATE INDEX IF NOT EXISTS idx_fact_rec_date ON analytics.fact_recommendation_event (date_key);
CREATE INDEX IF NOT EXISTS idx_fact_rec_course ON analytics.fact_recommendation_event (course_key);
CREATE INDEX IF NOT EXISTS idx_fact_rec_model ON analytics.fact_recommendation_event (model_key);
CREATE INDEX IF NOT EXISTS idx_fact_rec_student ON analytics.fact_recommendation_event (student_key);
CREATE INDEX IF NOT EXISTS idx_fact_rec_request ON analytics.fact_recommendation_event (request_id);

-- ============================================================================
-- 12. ETL CONTROL: etl_batch_logs (analytics.etl_batch_logs)
-- Giám sát và ghi nhận trạng thái nạp dữ liệu theo lô (Batch ETL)
-- ============================================================================
CREATE TABLE IF NOT EXISTS analytics.etl_batch_logs (
    batch_id BIGSERIAL PRIMARY KEY,
    batch_uuid VARCHAR(64) NOT NULL UNIQUE,
    source_name VARCHAR(64) NOT NULL,                          -- 'OLTP_PostgreSQL', 'Crawl_Dataset'...
    environment VARCHAR(16) NOT NULL DEFAULT 'SANDBOX',

    dataset_version VARCHAR(128) NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'running',             -- 'running', 'success', 'failed'
    rows_read INT NOT NULL DEFAULT 0,
    rows_inserted INT NOT NULL DEFAULT 0,
    rows_updated INT NOT NULL DEFAULT 0,
    rows_rejected INT NOT NULL DEFAULT 0,
    error_summary TEXT NULL,
    CONSTRAINT ck_etl_batch_status CHECK (status IN ('running', 'success', 'failed'))
);

CREATE OR REPLACE VIEW analytics.v_superset_etl_status AS
SELECT
    environments.source_label,
    latest.batch_uuid AS latest_batch_id,
    latest.status AS latest_batch_status,
    latest.started_at AS latest_batch_started_at,
    latest.finished_at AS latest_batch_finished_at,
    successful.finished_at AS last_successful_refresh_at,
    latest.rows_read,
    latest.rows_inserted,
    latest.rows_updated,
    latest.rows_rejected
FROM (VALUES ('REAL'), ('SANDBOX'), ('DEMO')) AS environments(source_label)
LEFT JOIN LATERAL (
    SELECT
        batch_uuid,
        status,
        started_at,
        finished_at,
        rows_read,
        rows_inserted,
        rows_updated,
        rows_rejected
    FROM analytics.etl_batch_logs
    WHERE environment = environments.source_label
    ORDER BY started_at DESC, batch_id DESC
    LIMIT 1
) AS latest ON TRUE
LEFT JOIN LATERAL (
    SELECT MAX(finished_at) AS finished_at
    FROM analytics.etl_batch_logs
    WHERE environment = environments.source_label
      AND status = 'success'
) AS successful ON TRUE;

-- ============================================================================
-- 13. HÀM TẠO DỮ LIỆU DIM_DATE TỰ ĐỘNG
-- Sinh tự động đầy đủ ngày lịch theo khoảng năm (ví dụ: 2025 - 2030)
-- ============================================================================
CREATE OR REPLACE FUNCTION analytics.populate_dim_date(p_start_date DATE, p_end_date DATE)
RETURNS VOID AS $$
BEGIN
    INSERT INTO analytics.dim_date (
        date_key,
        calendar_date,
        day_of_month,
        day_of_week,
        day_name,
        day_of_year,
        week_of_year,
        month_number,
        month_name,
        quarter_number,
        year_number,
        is_weekend,
        is_month_end
    )
    SELECT
        (EXTRACT(YEAR FROM d)::INT * 10000) + (EXTRACT(MONTH FROM d)::INT * 100) + EXTRACT(DAY FROM d)::INT AS date_key,
        d::DATE AS calendar_date,
        EXTRACT(DAY FROM d)::INT AS day_of_month,
        EXTRACT(ISODOW FROM d)::INT AS day_of_week,
        TO_CHAR(d, 'FMDay') AS day_name,
        EXTRACT(DOY FROM d)::INT AS day_of_year,
        EXTRACT(WEEK FROM d)::INT AS week_of_year,
        EXTRACT(MONTH FROM d)::INT AS month_number,
        TO_CHAR(d, 'FMMonth') AS month_name,
        EXTRACT(QUARTER FROM d)::INT AS quarter_number,
        EXTRACT(YEAR FROM d)::INT AS year_number,
        CASE WHEN EXTRACT(ISODOW FROM d) IN (6, 7) THEN TRUE ELSE FALSE END AS is_weekend,
        CASE WHEN (d + INTERVAL '1 day')::DATE = DATE_TRUNC('month', d + INTERVAL '1 month')::DATE THEN TRUE ELSE FALSE END AS is_month_end
    FROM GENERATE_SERIES(p_start_date, p_end_date, INTERVAL '1 day') AS s(d)
    ON CONFLICT (date_key) DO NOTHING;
END;
$$ LANGUAGE plpgsql;

-- Gọi nạp dữ liệu mẫu ban đầu từ 2025 đến 2030
SELECT analytics.populate_dim_date('2025-01-01'::DATE, '2030-12-31'::DATE);

-- ============================================================================
-- 14. MINH HỌA & QUY TẮC CHỐNG NHÂN ĐÔI DOANH THU (ANTI-CHASM TRAP)
-- ============================================================================
-- 
-- [CẢNH BÁO VI PHẠM]:
-- Truy vấn DƯỚI ĐÂY LÀ SAI vì join trực tiếp FactCashTransaction và FactLearningDaily:
-- 
-- SELECT c.title, SUM(fct.signed_amount_minor) as WRONG_REVENUE, SUM(fld.learning_minutes) as WRONG_MINUTES
-- FROM analytics.fact_cash_transaction fct
-- JOIN analytics.fact_learning_daily fld ON fct.course_key = fld.course_key AND fct.student_key = fld.student_key
-- JOIN analytics.dim_course c ON c.course_key = fct.course_key
-- GROUP BY c.title;
-- --> KẾT QUẢ: 1 giao dịch thanh toán bị nhân lên N lần tương ứng N ngày học của học viên!
-- 
-- [CÁCH LÀM ĐÚNG]:
-- Sử dụng kỹ thuật Conformed Dimensions & CTEs độc lập:
-- ============================================================================

CREATE OR REPLACE VIEW analytics.v_course_performance_summary AS
WITH financial_summary AS (
    SELECT
        fct.course_key,
        COUNT(CASE WHEN fct.transaction_type = 'PAYMENT' THEN 1 END) AS payment_transactions_count,
        COUNT(CASE WHEN fct.transaction_type = 'REFUND' THEN 1 END) AS refund_transactions_count,
        SUM(CASE WHEN fct.transaction_type = 'PAYMENT' THEN fct.signed_amount_minor ELSE 0 END) AS gross_revenue_minor,
        SUM(CASE WHEN fct.transaction_type = 'REFUND' THEN ABS(fct.signed_amount_minor) ELSE 0 END) AS refund_amount_minor,
        SUM(fct.signed_amount_minor) AS net_revenue_minor
    FROM analytics.fact_cash_transaction fct
    WHERE fct.environment = 'SANDBOX' -- Lọc theo môi trường
    GROUP BY fct.course_key
),
learning_summary AS (
    SELECT
        fld.course_key,
        COUNT(DISTINCT fld.student_key) AS active_learners_count,
        SUM(fld.learning_minutes) AS total_learning_minutes,
        SUM(fld.lessons_completed) AS total_lessons_completed,
        SUM(fld.materials_completed) AS total_materials_completed,
        SUM(fld.quiz_attempt_count) AS total_quiz_attempts,
        CASE
            WHEN SUM(fld.quiz_score_count) > 0 THEN ROUND(SUM(fld.quiz_score_sum) / SUM(fld.quiz_score_count), 2)
            ELSE NULL
        END AS weighted_avg_quiz_score
    FROM analytics.fact_learning_daily fld
    GROUP BY fld.course_key
),
enrollment_summary AS (
    SELECT
        fe.course_key,
        COUNT(fe.enrollment_fact_key) AS total_enrollments,
        COUNT(CASE WHEN fe.enrollment_status = 'completed' THEN 1 END) AS completed_enrollments,
        ROUND(AVG(fe.progress_pct), 2) AS avg_course_progress_pct
    FROM analytics.fact_enrollment fe
    WHERE fe.environment = 'SANDBOX'
    GROUP BY fe.course_key
),
recommendation_summary AS (
    SELECT
        fre.course_key,
        SUM(fre.impression_count) AS total_impressions,
        SUM(fre.click_count) AS total_clicks,
        SUM(fre.enrollment_count) AS total_attributed_enrollments,
        CASE
            WHEN SUM(fre.impression_count) > 0 THEN ROUND(SUM(fre.click_count)::NUMERIC / SUM(fre.impression_count), 4)
            ELSE NULL
        END AS ctr,
        ROUND(AVG(fre.score), 2) AS avg_ai_score
    FROM analytics.fact_recommendation_event fre
    GROUP BY fre.course_key
)
SELECT
    c.course_key,
    c.course_natural_key,
    c.title AS course_title,
    c.offer_type,
    c.approval_status,
    c.source_name,
    c.level,
    -- Chỉ số tài chính (từ financial_summary)
    COALESCE(fin.gross_revenue_minor, 0) AS gross_revenue_minor,
    COALESCE(fin.refund_amount_minor, 0) AS refund_amount_minor,
    COALESCE(fin.net_revenue_minor, 0) AS net_revenue_minor,
    COALESCE(fin.payment_transactions_count, 0) AS payment_count,
    -- Chỉ số ghi danh (từ enrollment_summary)
    COALESCE(enr.total_enrollments, 0) AS total_enrollments,
    COALESCE(enr.completed_enrollments, 0) AS completed_enrollments,
    COALESCE(enr.avg_course_progress_pct, 0.0) AS avg_course_progress_pct,
    -- Chỉ số học tập (từ learning_summary)
    COALESCE(lrn.active_learners_count, 0) AS active_learners_count,
    COALESCE(lrn.total_learning_minutes, 0.0) AS total_learning_minutes,
    COALESCE(lrn.total_lessons_completed, 0) AS total_lessons_completed,
    COALESCE(lrn.total_materials_completed, 0) AS total_materials_completed,
    lrn.weighted_avg_quiz_score,
    -- Chỉ số AI gợi ý (từ recommendation_summary)
    COALESCE(rec.total_impressions, 0) AS total_impressions,
    COALESCE(rec.total_clicks, 0) AS total_clicks,
    COALESCE(rec.total_attributed_enrollments, 0) AS total_attributed_enrollments,
    rec.ctr AS recommendation_ctr,
    rec.avg_ai_score
FROM analytics.dim_course c
LEFT JOIN financial_summary fin ON fin.course_key = c.course_key
LEFT JOIN enrollment_summary enr ON enr.course_key = c.course_key
LEFT JOIN learning_summary lrn ON lrn.course_key = c.course_key
LEFT JOIN recommendation_summary rec ON rec.course_key = c.course_key
WHERE c.is_current = TRUE;

-- ============================================================================
-- PHÂN QUYỀN TRUY CẬP (ANALYTICS SECURITY)
-- Cấp quyền chỉ đọc cho role phân tích viên / Apache Superset
-- ============================================================================
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analytics_ro') THEN
        GRANT USAGE ON SCHEMA analytics TO analytics_ro;
        GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO analytics_ro;
        ALTER DEFAULT PRIVILEGES IN SCHEMA analytics GRANT SELECT ON TABLES TO analytics_ro;
    END IF;
END
$$;
