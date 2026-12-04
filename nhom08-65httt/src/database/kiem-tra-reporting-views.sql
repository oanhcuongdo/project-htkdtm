-- CF-005: Truy vấn kiểm tra toàn vẹn 8 view dưới schema reporting
-- (được tạo bởi src/database/reporting-views-bi.sql theo docs/postgresql-view-tu-dien-kpi.md).

-- =============================================================================
-- 1. Kiểm tra số dòng hiện có trên từng view reporting
-- =============================================================================
SELECT 'reporting.v_current_prices' AS view_name, COUNT(*) AS row_count FROM reporting.v_current_prices
UNION ALL
SELECT 'reporting.v_latest_exchange_rates', COUNT(*) FROM reporting.v_latest_exchange_rates
UNION ALL
SELECT 'reporting.v_latest_collection_runs', COUNT(*) FROM reporting.v_latest_collection_runs
UNION ALL
SELECT 'reporting.v_ico_robustas_kpi', COUNT(*) FROM reporting.v_ico_robustas_kpi
UNION ALL
SELECT 'reporting.v_current_price_summary', COUNT(*) FROM reporting.v_current_price_summary
UNION ALL
SELECT 'reporting.v_news_quality_by_source', COUNT(*) FROM reporting.v_news_quality_by_source
UNION ALL
SELECT 'reporting.v_news_topics', COUNT(*) FROM reporting.v_news_topics
UNION ALL
SELECT 'reporting.v_collection_history', COUNT(*) FROM reporting.v_collection_history;

-- =============================================================================
-- 2. Kiểm tra tính duy nhất trên v_current_prices (phải trả 0 dòng)
-- =============================================================================
SELECT series_id,
       effective_date,
       COUNT(*) AS duplicate_current_count
FROM reporting.v_current_prices
GROUP BY series_id, effective_date
HAVING COUNT(*) > 1;

-- =============================================================================
-- 3. Kiểm tra tính duy nhất trên v_latest_exchange_rates (phải trả 0 dòng)
-- =============================================================================
SELECT source_code,
       currency_code,
       rate_type,
       COUNT(*) AS duplicate_fx_count
FROM reporting.v_latest_exchange_rates
GROUP BY source_code, currency_code, rate_type
HAVING COUNT(*) > 1;

-- =============================================================================
-- 4. Đọc toàn bộ KPI ICO Robustas và bảng tổng hợp nguồn/chất lượng
-- =============================================================================
SELECT * FROM reporting.v_ico_robustas_kpi;

SELECT * FROM reporting.v_latest_collection_runs ORDER BY source_code;

SELECT * FROM reporting.v_current_price_summary
ORDER BY source_code, price_type, market, unit;

SELECT * FROM reporting.v_news_quality_by_source ORDER BY source_code;

SELECT * FROM reporting.v_news_topics ORDER BY source_code, published_at DESC;

SELECT * FROM reporting.v_collection_history ORDER BY started_at DESC, run_id DESC;
