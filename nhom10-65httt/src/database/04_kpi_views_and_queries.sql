-- ============================================================================
-- HỆ THỐNG KINH DOANH THÔNG MINH PHÂN TÍCH GIÁ PHÒNG & HIỆU QUẢ KINH DOANH KHÁCH SẠN
-- Nhóm 10 - Lớp 65HTTT | Phụ trách CSDL: Bùi Ngọc Tùng Sơn (2351160546)
-- Tệp: 04_kpi_views_and_queries.sql
-- Mô tả: Các View tổng hợp và truy vấn phân tích KPI (tương thích PostgreSQL & SQLite)
-- ============================================================================

DROP VIEW IF EXISTS vw_price_monthly_trend;
DROP VIEW IF EXISTS vw_price_by_city_segment;
DROP VIEW IF EXISTS vw_price_by_room_type;
DROP VIEW IF EXISTS vw_performance_monthly;
DROP VIEW IF EXISTS vw_performance_hotel_ranking;
DROP VIEW IF EXISTS vw_data_quality_summary;

-- ----------------------------------------------------------------------------
-- VIEW 1: Xu hướng giá phòng quan sát & Mức biến động giá theo tháng (MoM %)
-- KPI: Giá phòng trung bình quan sát (ADR quan sát), Mức biến động giá (%)
-- ----------------------------------------------------------------------------
CREATE VIEW vw_price_monthly_trend AS
WITH monthly_base AS (
    SELECT
        d.year_num,
        d.month_num,
        d.month_label,
        d.season_name,
        COUNT(fp.price_id) AS record_count,
        ROUND(AVG(fp.observed_price_vnd), 0) AS avg_observed_price_vnd,
        ROUND(MIN(fp.observed_price_vnd), 0) AS min_price_vnd,
        ROUND(MAX(fp.observed_price_vnd), 0) AS max_price_vnd
    FROM fact_price fp
    JOIN dim_date d ON fp.stay_date_id = d.date_id
    GROUP BY d.year_num, d.month_num, d.month_label, d.season_name
)
SELECT
    year_num,
    month_num,
    month_label,
    season_name,
    record_count,
    avg_observed_price_vnd,
    min_price_vnd,
    max_price_vnd,
    LAG(avg_observed_price_vnd) OVER (ORDER BY year_num, month_num) AS prev_month_avg_price_vnd,
    CASE
        WHEN LAG(avg_observed_price_vnd) OVER (ORDER BY year_num, month_num) IS NULL THEN NULL
        WHEN LAG(avg_observed_price_vnd) OVER (ORDER BY year_num, month_num) = 0 THEN NULL
        ELSE ROUND(
            (avg_observed_price_vnd - LAG(avg_observed_price_vnd) OVER (ORDER BY year_num, month_num)) * 100.0
            / LAG(avg_observed_price_vnd) OVER (ORDER BY year_num, month_num),
            2
        )
    END AS mom_price_change_pct
FROM monthly_base;

-- ----------------------------------------------------------------------------
-- VIEW 2: Phân tích giá phòng theo khu vực (thành phố) và phân khúc hạng sao
-- ----------------------------------------------------------------------------
CREATE VIEW vw_price_by_city_segment AS
SELECT
    h.city,
    h.star_rating,
    COUNT(DISTINCT h.hotel_id) AS hotel_count,
    COUNT(fp.price_id) AS price_observations,
    ROUND(AVG(fp.observed_price_vnd), 0) AS avg_observed_price_vnd,
    ROUND(MIN(fp.observed_price_vnd), 0) AS min_price_vnd,
    ROUND(MAX(fp.observed_price_vnd), 0) AS max_price_vnd
FROM fact_price fp
JOIN dim_hotel h ON fp.hotel_id = h.hotel_id
GROUP BY h.city, h.star_rating;

-- ----------------------------------------------------------------------------
-- VIEW 3: Phân tích giá phòng theo loại phòng
-- ----------------------------------------------------------------------------
CREATE VIEW vw_price_by_room_type AS
SELECT
    r.room_type_id,
    r.room_type_name,
    r.max_guests,
    r.price_multiplier,
    COUNT(fp.price_id) AS price_observations,
    ROUND(AVG(fp.observed_price_vnd), 0) AS avg_observed_price_vnd,
    ROUND(MIN(fp.observed_price_vnd), 0) AS min_price_vnd,
    ROUND(MAX(fp.observed_price_vnd), 0) AS max_price_vnd
FROM fact_price fp
JOIN dim_room r ON fp.room_type_id = r.room_type_id
GROUP BY r.room_type_id, r.room_type_name, r.max_guests, r.price_multiplier;

-- ----------------------------------------------------------------------------
-- VIEW 4: Tổng hợp hiệu quả kinh doanh theo tháng (Doanh thu, Occupancy, ADR, RevPAR)
-- ----------------------------------------------------------------------------
CREATE VIEW vw_performance_monthly AS
SELECT
    d.year_num,
    d.month_num,
    d.month_label,
    d.season_name,
    SUM(perf.available_rooms) AS total_available_room_nights,
    SUM(perf.sold_rooms) AS total_sold_room_nights,
    ROUND(SUM(perf.room_revenue_vnd), 0) AS total_revenue_vnd,
    ROUND(SUM(perf.room_revenue_vnd) / 1000000000.0, 2) AS total_revenue_billion_vnd,
    ROUND(SUM(perf.operating_cost_vnd), 0) AS total_operating_cost_vnd,
    ROUND(SUM(perf.sold_rooms) * 100.0 / NULLIF(SUM(perf.available_rooms), 0), 2) AS occupancy_rate_pct,
    ROUND(SUM(perf.room_revenue_vnd) / NULLIF(SUM(perf.sold_rooms), 0), 0) AS adr_vnd,
    ROUND(SUM(perf.room_revenue_vnd) / NULLIF(SUM(perf.available_rooms), 0), 0) AS revpar_vnd
FROM fact_performance perf
JOIN dim_date d ON perf.period_date_id = d.date_id
GROUP BY d.year_num, d.month_num, d.month_label, d.season_name;

-- ----------------------------------------------------------------------------
-- VIEW 5: Xếp hạng khách sạn theo hiệu quả kinh doanh (RevPAR, ADR, Occupancy, Doanh thu)
-- ----------------------------------------------------------------------------
CREATE VIEW vw_performance_hotel_ranking AS
SELECT
    h.hotel_id,
    h.hotel_code,
    h.hotel_name,
    h.city,
    h.area,
    h.star_rating,
    h.guest_rating,
    h.total_rooms,
    ROUND(SUM(perf.room_revenue_vnd), 0) AS annual_revenue_vnd,
    ROUND(SUM(perf.room_revenue_vnd) / 12.0, 0) AS avg_monthly_revenue_vnd,
    ROUND(SUM(perf.sold_rooms) * 100.0 / NULLIF(SUM(perf.available_rooms), 0), 2) AS avg_occupancy_rate_pct,
    ROUND(SUM(perf.room_revenue_vnd) / NULLIF(SUM(perf.sold_rooms), 0), 0) AS avg_adr_vnd,
    ROUND(SUM(perf.room_revenue_vnd) / NULLIF(SUM(perf.available_rooms), 0), 0) AS avg_revpar_vnd,
    RANK() OVER (ORDER BY SUM(perf.room_revenue_vnd) / NULLIF(SUM(perf.available_rooms), 0) DESC) AS revpar_rank
FROM fact_performance perf
JOIN dim_hotel h ON perf.hotel_id = h.hotel_id
GROUP BY h.hotel_id, h.hotel_code, h.hotel_name, h.city, h.area, h.star_rating, h.guest_rating, h.total_rooms;

-- ----------------------------------------------------------------------------
-- VIEW 6: Giám sát chất lượng dữ liệu hệ thống (Data Quality Summary)
-- ----------------------------------------------------------------------------
CREATE VIEW vw_data_quality_summary AS
SELECT
    'dim_hotel' AS table_name,
    COUNT(*) AS total_records,
    SUM(CASE WHEN hotel_name IS NULL OR city IS NULL OR base_price_vnd <= 0 THEN 1 ELSE 0 END) AS invalid_records
FROM dim_hotel
UNION ALL
SELECT
    'fact_price' AS table_name,
    COUNT(*) AS total_records,
    SUM(CASE WHEN observed_price_vnd <= 0 OR guest_count <= 0 THEN 1 ELSE 0 END) AS invalid_records
FROM fact_price
UNION ALL
SELECT
    'fact_performance' AS table_name,
    COUNT(*) AS total_records,
    SUM(CASE WHEN sold_rooms > available_rooms OR room_revenue_vnd < 0 OR occupancy_rate_pct > 100 THEN 1 ELSE 0 END) AS invalid_records
FROM fact_performance;

-- ============================================================================
-- CÁC TRUY VẤN PHÂN TÍCH MẪU (AD-HOC BI QUERIES)
-- ============================================================================
-- 1) Xu hướng giá & mức biến động MoM 12 tháng:
--    SELECT * FROM vw_price_monthly_trend ORDER BY year_num, month_num;
--
-- 2) So sánh giá phòng trung bình giữa các thành phố:
--    SELECT city, SUM(hotel_count) AS hotels, ROUND(AVG(avg_observed_price_vnd), 0) AS avg_price_vnd
--    FROM vw_price_by_city_segment GROUP BY city ORDER BY avg_price_vnd DESC;
--
-- 3) Top 10 khách sạn có RevPAR cao nhất:
--    SELECT revpar_rank, hotel_name, city, star_rating, avg_adr_vnd, avg_occupancy_rate_pct, avg_revpar_vnd
--    FROM vw_performance_hotel_ranking ORDER BY revpar_rank LIMIT 10;
--
-- 4) Hiệu quả kinh doanh theo từng mùa du lịch:
--    SELECT season_name, ROUND(AVG(occupancy_rate_pct), 2) AS avg_occ_pct,
--           ROUND(AVG(adr_vnd), 0) AS avg_adr_vnd, ROUND(AVG(revpar_vnd), 0) AS avg_revpar_vnd
--    FROM vw_performance_monthly GROUP BY season_name ORDER BY avg_revpar_vnd DESC;
