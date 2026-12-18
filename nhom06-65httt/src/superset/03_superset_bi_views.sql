-- =============================================================================
-- FILE 03: TAO CAC VIEW PHAN TICH CHUAN HOA CHO APACHE SUPERSET
-- Co so du lieu: ceramic_bi_db (PostgreSQL)
-- Mo hinh nguon: 02_init_olap_star_schema.sql (5 dim_* + 3 fact_*)
-- =============================================================================

SET client_encoding = 'UTF8';

-- 1. View cho Dashboard 1: Tong quan thi truong (Gia tri NK, Tang truong, So sanh QG)
CREATE OR REPLACE VIEW vw_superset_d1_market_overview AS
SELECT
    t.year,
    t.quarter,
    CONCAT('Q', t.quarter, '/', t.year) AS period_quarter,
    m.country_code,
    m.country_name,
    m.region_continent,
    m.is_key_market,
    p.category_code,
    p.category_name_vi,
    p.hs_code,
    f.trade_flow,
    f.trade_value_usd,
    ROUND((f.trade_value_usd / 1000000.0)::numeric, 2) AS trade_value_musd,
    f.net_weight_kg,
    f.market_share_pct,
    f.yoy_growth_rate AS cagr_or_yoy_pct,
    f.search_interest_score,
    f.keyword_breakout_pct
FROM fact_market_demand f
JOIN dim_time t ON f.time_key = t.time_key
JOIN dim_market m ON f.market_key = m.market_key
JOIN dim_product p ON f.product_key = p.product_key
WHERE m.state_region_code = 'ALL';

-- 2. View cho Dashboard 2: Phan tich thi hieu (San pham, Mau sac, Hinh dang, Chat lieu, Phong cach)
CREATE OR REPLACE VIEW vw_superset_d2_taste_analysis AS
SELECT
    t.year,
    m.country_code,
    m.country_name,
    p.category_code,
    p.category_name_vi,
    p.product_name,
    p.color,
    p.shape,
    p.material,
    p.style,
    p.price_segment,
    p.is_dishwasher_safe,
    p.is_heat_resistant,
    sa.platform_source,
    f.rating_stars,
    f.market_price_usd,
    f.review_count
FROM fact_customer_review f
JOIN dim_time t ON f.time_key = t.time_key
JOIN dim_market m ON f.market_key = m.market_key
JOIN dim_product p ON f.product_key = p.product_key
JOIN dim_sentiment_aspect sa ON f.aspect_key = sa.aspect_key
WHERE p.product_origin = 'International';

-- 3. View cho Dashboard 3: Phan tich khach hang AI/NLP (Cam xuc & Khia canh khen/che)
CREATE OR REPLACE VIEW vw_superset_d3_customer_sentiment AS
SELECT
    t.year,
    t.quarter,
    m.country_code,
    m.country_name,
    p.category_code,
    p.category_name_vi,
    sa.platform_source,
    sa.sentiment_label,
    sa.aspect_category,
    sa.aspect_sentiment,
    f.rating_stars,
    f.sentiment_score,
    f.review_count,
    f.positive_review_flag,
    f.negative_review_flag
FROM fact_customer_review f
JOIN dim_time t ON f.time_key = t.time_key
JOIN dim_market m ON f.market_key = m.market_key
JOIN dim_product p ON f.product_key = p.product_key
JOIN dim_sentiment_aspect sa ON f.aspect_key = sa.aspect_key;

-- 4. View cho Dashboard 4 & DSS: San pham, Nha cung cap & De xuat dat hang
CREATE OR REPLACE VIEW vw_superset_d4_supplier_recommendation AS
SELECT
    t.year,
    t.quarter,
    m.country_code,
    m.country_name,
    p.category_code,
    p.category_name_vi,
    p.product_name,
    p.color,
    p.material,
    p.style,
    s.supplier_code,
    s.supplier_name,
    s.specialization,
    s.avg_lead_time_days,
    s.reliability_rating,
    r.domestic_price_vnd,
    r.domestic_price_usd,
    r.supplier_monthly_capacity,
    r.attribute_match_score,
    r.market_demand_score,
    r.estimated_margin_pct,
    r.overall_matching_score,
    r.recommended_order_qty,
    r.estimated_total_cost_vnd
FROM fact_supplier_recommendation r
JOIN dim_time t ON r.time_key = t.time_key
JOIN dim_market m ON r.market_key = m.market_key
JOIN dim_product p ON r.product_key = p.product_key
JOIN dim_supplier s ON r.supplier_key = s.supplier_key;
