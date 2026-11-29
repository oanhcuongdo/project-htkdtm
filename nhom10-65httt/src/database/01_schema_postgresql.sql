-- ============================================================================
-- HỆ THỐNG KINH DOANH THÔNG MINH PHÂN TÍCH GIÁ PHÒNG & HIỆU QUẢ KINH DOANH KHÁCH SẠN
-- Nhóm 10 - Lớp 65HTTT | Phụ trách CSDL: Bùi Ngọc Tùng Sơn (2351160546)
-- Tệp: 01_schema_postgresql.sql
-- Mô tả: Lược đồ kho dữ liệu dạng sao (Star Schema) chuẩn PostgreSQL 15+
-- ============================================================================

DROP TABLE IF EXISTS etl_import_log CASCADE;
DROP TABLE IF EXISTS fact_performance CASCADE;
DROP TABLE IF EXISTS fact_price CASCADE;
DROP TABLE IF EXISTS dim_channel CASCADE;
DROP TABLE IF EXISTS dim_date CASCADE;
DROP TABLE IF EXISTS dim_room CASCADE;
DROP TABLE IF EXISTS dim_hotel CASCADE;

-- ----------------------------------------------------------------------------
-- 1. BẢNG CHIỀU KHÁCH SẠN (Dim_Hotel)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_hotel (
    hotel_id        INTEGER PRIMARY KEY,
    hotel_code      VARCHAR(20) NOT NULL UNIQUE,
    hotel_name      VARCHAR(150) NOT NULL UNIQUE,
    city            VARCHAR(80) NOT NULL,
    area            VARCHAR(100) NOT NULL,
    star_rating     SMALLINT NOT NULL CHECK (star_rating BETWEEN 1 AND 5),
    guest_rating    NUMERIC(3, 1) NOT NULL CHECK (guest_rating BETWEEN 0.0 AND 5.0),
    total_rooms     INTEGER NOT NULL CHECK (total_rooms > 0),
    base_price_vnd  NUMERIC(14, 2) NOT NULL CHECK (base_price_vnd > 0),
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 2. BẢNG CHIỀU LOẠI PHÒNG (Dim_Room)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_room (
    room_type_id     INTEGER PRIMARY KEY,
    room_type_name   VARCHAR(60) NOT NULL UNIQUE,
    max_guests       SMALLINT NOT NULL CHECK (max_guests > 0),
    price_multiplier NUMERIC(5, 2) NOT NULL CHECK (price_multiplier > 0),
    amenities        TEXT
);

-- ----------------------------------------------------------------------------
-- 3. BẢNG CHIỀU THỜI GIAN (Dim_Date)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_date (
    date_id           INTEGER PRIMARY KEY,
    full_date         DATE NOT NULL UNIQUE,
    day_of_month      SMALLINT NOT NULL CHECK (day_of_month BETWEEN 1 AND 31),
    month_num         SMALLINT NOT NULL CHECK (month_num BETWEEN 1 AND 12),
    month_label       VARCHAR(10) NOT NULL,
    quarter_num       SMALLINT NOT NULL CHECK (quarter_num BETWEEN 1 AND 4),
    year_num          SMALLINT NOT NULL CHECK (year_num >= 2020),
    day_of_week       SMALLINT NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
    is_weekend        BOOLEAN NOT NULL DEFAULT FALSE,
    season_name       VARCHAR(30) NOT NULL,
    seasonality_index NUMERIC(4, 2) NOT NULL CHECK (seasonality_index > 0)
);

-- ----------------------------------------------------------------------------
-- 4. BẢNG CHIỀU KÊNH / NGUỒN DỮ LIỆU (Dim_Channel)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_channel (
    channel_id    INTEGER PRIMARY KEY,
    channel_name  VARCHAR(80) NOT NULL UNIQUE,
    channel_type  VARCHAR(40) NOT NULL,
    description   TEXT
);

-- ----------------------------------------------------------------------------
-- 5. BẢNG SỰ KIỆN GIÁ PHÒNG QUAN SÁT (Fact_Price)
-- ----------------------------------------------------------------------------
CREATE TABLE fact_price (
    price_id            BIGSERIAL PRIMARY KEY,
    hotel_id            INTEGER NOT NULL REFERENCES dim_hotel(hotel_id) ON DELETE RESTRICT,
    room_type_id        INTEGER NOT NULL REFERENCES dim_room(room_type_id) ON DELETE RESTRICT,
    observed_date_id    INTEGER NOT NULL REFERENCES dim_date(date_id) ON DELETE RESTRICT,
    stay_date_id        INTEGER NOT NULL REFERENCES dim_date(date_id) ON DELETE RESTRICT,
    channel_id          INTEGER NOT NULL REFERENCES dim_channel(channel_id) ON DELETE RESTRICT,
    guest_count         SMALLINT NOT NULL DEFAULT 2 CHECK (guest_count > 0),
    observed_price_vnd  NUMERIC(14, 2) NOT NULL CHECK (observed_price_vnd > 0),
    tax_fee_vnd         NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (tax_fee_vnd >= 0),
    cancellation_policy VARCHAR(80) NOT NULL DEFAULT 'Miễn phí hủy trước 24h',
    is_simulated        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fact_price_observation UNIQUE (hotel_id, room_type_id, observed_date_id, stay_date_id, channel_id)
);

-- ----------------------------------------------------------------------------
-- 6. BẢNG SỰ KIỆN HIỆU QUẢ KINH DOANH (Fact_Performance)
-- ----------------------------------------------------------------------------
CREATE TABLE fact_performance (
    performance_id     BIGSERIAL PRIMARY KEY,
    hotel_id           INTEGER NOT NULL REFERENCES dim_hotel(hotel_id) ON DELETE RESTRICT,
    period_date_id     INTEGER NOT NULL REFERENCES dim_date(date_id) ON DELETE RESTRICT,
    available_rooms    INTEGER NOT NULL CHECK (available_rooms > 0),
    sold_rooms         INTEGER NOT NULL CHECK (sold_rooms >= 0 AND sold_rooms <= available_rooms),
    room_revenue_vnd   NUMERIC(16, 2) NOT NULL CHECK (room_revenue_vnd >= 0),
    operating_cost_vnd NUMERIC(16, 2) NOT NULL DEFAULT 0 CHECK (operating_cost_vnd >= 0),
    occupancy_rate_pct NUMERIC(5, 2) NOT NULL CHECK (occupancy_rate_pct BETWEEN 0 AND 100),
    adr_vnd            NUMERIC(14, 2) NOT NULL CHECK (adr_vnd >= 0),
    revpar_vnd         NUMERIC(14, 2) NOT NULL CHECK (revpar_vnd >= 0),
    is_simulated       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fact_perf_hotel_period UNIQUE (hotel_id, period_date_id)
);

-- ----------------------------------------------------------------------------
-- 7. BẢNG NHẬT KÝ NẠP & KIỂM SOÁT CHẤT LƯỢNG DỮ LIỆU (ETL_Import_Log)
-- ----------------------------------------------------------------------------
CREATE TABLE etl_import_log (
    log_id         BIGSERIAL PRIMARY KEY,
    channel_id     INTEGER REFERENCES dim_channel(channel_id) ON DELETE SET NULL,
    file_name      VARCHAR(255) NOT NULL,
    imported_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_rows     INTEGER NOT NULL DEFAULT 0 CHECK (total_rows >= 0),
    valid_rows     INTEGER NOT NULL DEFAULT 0 CHECK (valid_rows >= 0),
    duplicate_rows INTEGER NOT NULL DEFAULT 0 CHECK (duplicate_rows >= 0),
    invalid_rows   INTEGER NOT NULL DEFAULT 0 CHECK (invalid_rows >= 0),
    status         VARCHAR(30) NOT NULL CHECK (status IN ('SUCCESS', 'PARTIAL', 'FAILED')),
    notes          TEXT
);

-- ----------------------------------------------------------------------------
-- CHỈ MỤC TỐI ƯU TRUY VẤN PHÂN TÍCH (INDEXES)
-- ----------------------------------------------------------------------------
CREATE INDEX idx_dim_hotel_city_stars ON dim_hotel (city, star_rating);
CREATE INDEX idx_dim_date_year_month ON dim_date (year_num, month_num);
CREATE INDEX idx_fact_price_hotel_date ON fact_price (hotel_id, stay_date_id);
CREATE INDEX idx_fact_price_room_date ON fact_price (room_type_id, stay_date_id);
CREATE INDEX idx_fact_price_channel ON fact_price (channel_id);
CREATE INDEX idx_fact_perf_period ON fact_performance (period_date_id, hotel_id);
