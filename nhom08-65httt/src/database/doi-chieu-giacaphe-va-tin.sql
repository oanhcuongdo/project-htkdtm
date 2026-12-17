-- CF-005: Truy vấn SQL chỉ đọc đối chiếu giá Giacaphe (nội địa & kỳ hạn) và tin thị trường (TT04).
-- Bảng thực tế theo docs/postgresql-view-tu-dien-kpi.md:
--   market_source, dw_price_series, dw_price_observation, news_article.
-- Quy ước: tách riêng price_type (domestic vs futures_republished), market và contract_code;
-- không gộp giá khác đơn vị; thiếu dữ liệu trả NULL.

-- =============================================================================
-- 1. Giá Giacaphe mới nhất hợp lệ cho từng chuỗi (nội địa và kỳ hạn tách riêng)
-- =============================================================================
SELECT DISTINCT ON (series.id)
       s.code AS source,
       series.code AS series,
       series.name AS series_name,
       series.price_type,
       series.market,
       series.contract_code,
       series.currency,
       series.unit,
       o.effective_date,
       o.value AS latest_value,
       o.revision,
       o.id AS observation_id,
       r.collected_at
FROM dw_price_observation AS o
JOIN dw_price_series AS series ON series.id = o.series_id
JOIN market_source AS s ON s.id = series.source_id
JOIN raw_collection_run AS r ON r.id = o.run_id
WHERE s.code = 'giacaphe'
  AND o.is_current = TRUE
  AND o.value > 0
ORDER BY series.id, o.effective_date DESC, o.id DESC;

-- =============================================================================
-- 2. Biến động giá Giacaphe giữa 2 quan sát hợp lệ liên tiếp theo từng chuỗi
-- =============================================================================
WITH ranked_giacaphe AS (
    SELECT series.id AS series_id,
           series.code AS series,
           series.price_type,
           series.market,
           series.contract_code,
           series.currency,
           series.unit,
           o.effective_date,
           o.value,
           ROW_NUMBER() OVER (
               PARTITION BY series.id
               ORDER BY o.effective_date DESC, o.id DESC
           ) AS rn
    FROM dw_price_observation AS o
    JOIN dw_price_series AS series ON series.id = o.series_id
    JOIN market_source AS s ON s.id = series.source_id
    WHERE s.code = 'giacaphe'
      AND o.is_current = TRUE
      AND o.value > 0
),
latest AS (
    SELECT * FROM ranked_giacaphe WHERE rn = 1
),
previous AS (
    SELECT * FROM ranked_giacaphe WHERE rn = 2
)
SELECT l.series,
       l.price_type,
       l.market,
       l.contract_code,
       l.currency,
       l.unit,
       l.effective_date AS latest_date,
       l.value AS latest_value,
       p.effective_date AS previous_date,
       p.value AS previous_value,
       CASE
           WHEN p.value IS NULL OR p.value <= 0 THEN NULL
           ELSE ROUND(((l.value - p.value) / p.value) * 100, 4)
       END AS pct_change_4dp
FROM latest AS l
LEFT JOIN previous AS p ON p.series_id = l.series_id
ORDER BY l.price_type, l.market, l.contract_code, l.series;

-- =============================================================================
-- 3. Phân bố tin thị trường theo chủ đề và trạng thái chất lượng (TT04)
-- Dùng COALESCE cho topic/published_at rỗng, không trộn tin hợp lệ (valid) với partial.
-- =============================================================================
SELECT s.code AS source,
       COALESCE(NULLIF(TRIM(n.topic), ''), 'Chưa phân chủ đề') AS topic_label,
       n.quality_status,
       COUNT(*) AS article_count,
       MIN(n.published_at) AS earliest_published_at,
       MAX(n.published_at) AS latest_published_at,
       MAX(n.collected_at) AS latest_collected_at
FROM news_article AS n
JOIN market_source AS s ON s.id = n.source_id
GROUP BY s.code, COALESCE(NULLIF(TRIM(n.topic), ''), 'Chưa phân chủ đề'), n.quality_status
ORDER BY s.code, article_count DESC, topic_label;

-- =============================================================================
-- 4. Kiểm tra trùng URL chuẩn trên news_article theo nguồn (phải trả 0 dòng)
-- =============================================================================
SELECT source_id,
       original_url,
       COUNT(*) AS duplicate_count
FROM news_article
GROUP BY source_id, original_url
HAVING COUNT(*) > 1;
