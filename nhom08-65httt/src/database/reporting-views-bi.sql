-- CF-005: Định nghĩa 8 view dưới schema reporting theo tài liệu docs/postgresql-view-tu-dien-kpi.md.
-- Chỉ tạo view đọc từ các bảng trong schema public (không thay đổi Django models/migrations).

CREATE SCHEMA IF NOT EXISTS reporting;

-- 1. Giá hiện hành kèm thông tin series, nguồn, run và raw hash (nếu có)
CREATE OR REPLACE VIEW reporting.v_current_prices AS
SELECT o.id AS observation_id,
       s.code AS source_code,
       s.name AS source_name,
       series.id AS series_id,
       series.code AS series_code,
       series.name AS series_name,
       series.commodity,
       series.price_type,
       series.market,
       series.contract_code,
       series.currency,
       series.unit,
       o.effective_date,
       o.value,
       o.revision,
       o.is_current,
       r.id AS run_id,
       r.collected_at,
       r.source_url,
       d.content_hash
FROM dw_price_observation AS o
JOIN dw_price_series AS series ON series.id = o.series_id
JOIN market_source AS s ON s.id = series.source_id
JOIN raw_collection_run AS r ON r.id = o.run_id
LEFT JOIN raw_document AS d ON d.id = r.raw_document_id
WHERE o.is_current = TRUE
  AND o.value > 0;

-- 2. Tỷ giá hiện hành mới nhất theo nguồn, ngoại tệ và loại giao dịch
CREATE OR REPLACE VIEW reporting.v_latest_exchange_rates AS
SELECT DISTINCT ON (s.code, fx.currency_code, fx.rate_type)
       fx.id AS observation_id,
       s.code AS source_code,
       s.name AS source_name,
       fx.currency_code,
       fx.currency_name,
       fx.rate_type,
       fx.value AS rate_vnd,
       fx.effective_at,
       fx.revision,
       r.id AS run_id,
       r.collected_at
FROM dw_fx_observation AS fx
JOIN market_source AS s ON s.id = fx.source_id
JOIN raw_collection_run AS r ON r.id = fx.run_id
WHERE fx.is_current = TRUE
  AND fx.value > 0
ORDER BY s.code, fx.currency_code, fx.rate_type, fx.effective_at DESC, fx.id DESC;

-- 3. Lần chạy collector mới nhất (ID lớn nhất) trên mỗi nguồn, kể cả khi thất bại
CREATE OR REPLACE VIEW reporting.v_latest_collection_runs AS
SELECT DISTINCT ON (s.id)
       s.id AS source_id,
       s.code AS source_code,
       s.name AS source_name,
       r.id AS run_id,
       r.status,
       r.http_status,
       r.started_at,
       r.collected_at,
       r.finished_at,
       r.rows_received,
       r.created_count,
       r.revised_count,
       r.unchanged_count,
       r.rejected_count,
       CASE
           WHEN r.rows_received IS NULL OR r.rows_received = 0 THEN NULL
           ELSE ROUND(((r.rows_received - r.rejected_count)::numeric / r.rows_received) * 100, 2)
       END AS valid_rate_pct
FROM market_source AS s
JOIN raw_collection_run AS r ON r.source_id = s.id
ORDER BY s.id, r.id DESC;

-- 4. KPI chuỗi ICO Robustas (giá mới nhất, giá liền trước, biến động, tuổi dữ liệu)
CREATE OR REPLACE VIEW reporting.v_ico_robustas_kpi AS
WITH ranked AS (
    SELECT o.id AS observation_id,
           o.effective_date,
           o.value,
           ROW_NUMBER() OVER (ORDER BY o.effective_date DESC, o.id DESC) AS rn
    FROM dw_price_observation AS o
    JOIN dw_price_series AS series ON series.id = o.series_id
    JOIN market_source AS s ON s.id = series.source_id
    WHERE s.code = 'ico'
      AND series.code = 'robustas'
      AND series.price_type = 'indicator'
      AND series.market = 'global'
      AND series.currency = 'USD'
      AND series.unit = 'usd_cent_per_lb'
      AND COALESCE(series.contract_code, '') = ''
      AND o.is_current = TRUE
      AND o.value > 0
      AND o.value < 10000000000
),
latest AS (
    SELECT * FROM ranked WHERE rn = 1
),
previous AS (
    SELECT * FROM ranked WHERE rn = 2
),
latest_ico_run AS (
    SELECT r.id AS latest_run_id,
           r.status AS latest_run_status
    FROM raw_collection_run AS r
    JOIN market_source AS s ON s.id = r.source_id
    WHERE s.code = 'ico'
    ORDER BY r.id DESC
    LIMIT 1
)
SELECT l.value AS latest_value,
       l.effective_date AS latest_effective_date,
       p.value AS previous_value,
       p.effective_date AS previous_effective_date,
       CASE
           WHEN p.value IS NULL THEN NULL
           ELSE (l.value - p.value)
       END AS change_value,
       CASE
           WHEN p.value IS NULL OR p.value <= 0 THEN NULL
           ELSE ROUND(((l.value - p.value) / p.value) * 100, 4)
       END AS change_pct,
       CASE
           WHEN p.value IS NULL THEN NULL
           WHEN l.value > p.value THEN 'up'
           WHEN l.value < p.value THEN 'down'
           ELSE 'flat'
       END AS change_direction,
       ((CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh')::date - l.effective_date) AS data_age_days,
       r.latest_run_id,
       r.latest_run_status,
       (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS reference_date_vn
FROM latest AS l
LEFT JOIN previous AS p ON TRUE
LEFT JOIN latest_ico_run AS r ON TRUE;

-- 5. Tổng hợp giá hiện hành theo nguồn, loại giá, thị trường, hàng hóa, tiền tệ, đơn vị
CREATE OR REPLACE VIEW reporting.v_current_price_summary AS
SELECT s.code AS source_code,
       series.price_type,
       series.market,
       series.commodity,
       series.currency,
       series.unit,
       COUNT(*) AS observation_count,
       MAX(o.effective_date) AS latest_effective_date,
       MIN(o.value) AS min_value,
       MAX(o.value) AS max_value
FROM dw_price_observation AS o
JOIN dw_price_series AS series ON series.id = o.series_id
JOIN market_source AS s ON s.id = series.source_id
WHERE o.is_current = TRUE
  AND o.value > 0
GROUP BY s.code, series.price_type, series.market, series.commodity, series.currency, series.unit;

-- 6. Chất lượng tin thị trường theo nguồn (không trả nội dung tin)
CREATE OR REPLACE VIEW reporting.v_news_quality_by_source AS
SELECT s.code AS source_code,
       s.name AS source_name,
       COUNT(*) FILTER (WHERE n.quality_status = 'valid') AS valid_count,
       COUNT(*) FILTER (WHERE n.quality_status = 'partial') AS partial_count,
       COUNT(*) FILTER (WHERE n.published_at IS NULL) AS missing_published_at_count,
       COUNT(*) FILTER (WHERE COALESCE(n.content_excerpt, '') = '') AS missing_excerpt_count,
       MAX(n.collected_at) AS latest_collected_at,
       ROUND(AVG(CHAR_LENGTH(COALESCE(n.content_excerpt, ''))), 2) AS avg_excerpt_length
FROM news_article AS n
JOIN market_source AS s ON s.id = n.source_id
GROUP BY s.code, s.name;

-- 7. Metadata bài viết cho TT04; không trả tiêu đề, URL hoặc excerpt.
-- Một dòng tương ứng một bài để Superset lọc theo ngày/chủ đề/trạng thái.
CREATE OR REPLACE VIEW reporting.v_news_topics AS
SELECT n.id AS article_id,
       s.code AS source_code,
       s.name AS source_name,
       n.published_at,
       COALESCE(NULLIF(TRIM(n.topic), ''), 'Chưa phân chủ đề') AS topic_label,
       n.quality_status,
       n.collected_at,
       1::bigint AS article_count
FROM news_article AS n
JOIN market_source AS s ON s.id = n.source_id;

-- 8. Lịch sử collector cho CL02/CL03; không đưa thông báo lỗi thô ra BI.
CREATE OR REPLACE VIEW reporting.v_collection_history AS
SELECT r.id AS run_id,
       s.code AS source_code,
       s.name AS source_name,
       r.status,
       r.http_status,
       r.started_at,
       r.collected_at,
       r.finished_at,
       r.rows_received,
       (r.rows_received - r.rejected_count) AS accepted_count,
       r.created_count,
       r.revised_count,
       r.unchanged_count,
       r.rejected_count,
       CASE
           WHEN r.rows_received = 0 THEN NULL
           ELSE ROUND(((r.rows_received - r.rejected_count)::numeric / r.rows_received) * 100, 2)
       END AS valid_rate_pct
FROM raw_collection_run AS r
JOIN market_source AS s ON s.id = r.source_id;
