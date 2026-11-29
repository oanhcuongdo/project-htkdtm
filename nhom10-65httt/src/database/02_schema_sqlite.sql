-- ============================================================================
-- HỆ THỐNG KINH DOANH THÔNG MINH PHÂN TÍCH GIÁ PHÒNG & HIỆU QUẢ KINH DOANH KHÁCH SẠN
-- Nhóm 10 - Lớp 65HTTT | Phụ trách CSDL: Bùi Ngọc Tùng Sơn (2351160546)
-- Tệp: 02_schema_sqlite.sql
-- Mô tả: Lược đồ Star Schema tương thích SQLite 3 (dùng cho kiểm thử & demo cục bộ)
-- ============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS etl_import_log;
DROP TABLE IF EXISTS fact_performance;
DROP TABLE IF EXISTS fact_price;
DROP TABLE IF EXISTS dim_channel;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_room;
DROP TABLE IF EXISTS dim_hotel;

CREATE TABLE dim_hotel (
    hotel_id        INTEGER PRIMARY KEY,
    hotel_code      TEXT NOT NULL UNIQUE,
    hotel_name      TEXT NOT NULL UNIQUE,
    city            TEXT NOT NULL,
    area            TEXT NOT NULL,
    star_rating     INTEGER NOT NULL CHECK (star_rating BETWEEN 1 AND 5),
    guest_rating    REAL NOT NULL CHECK (guest_rating BETWEEN 0.0 AND 5.0),
    total_rooms     INTEGER NOT NULL CHECK (total_rooms > 0),
    base_price_vnd  REAL NOT NULL CHECK (base_price_vnd > 0),
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE dim_room (
    room_type_id     INTEGER PRIMARY KEY,
    room_type_name   TEXT NOT NULL UNIQUE,
    max_guests       INTEGER NOT NULL CHECK (max_guests > 0),
    price_multiplier REAL NOT NULL CHECK (price_multiplier > 0),
    amenities        TEXT
);

CREATE TABLE dim_date (
    date_id           INTEGER PRIMARY KEY,
    full_date         TEXT NOT NULL UNIQUE,
    day_of_month      INTEGER NOT NULL CHECK (day_of_month BETWEEN 1 AND 31),
    month_num         INTEGER NOT NULL CHECK (month_num BETWEEN 1 AND 12),
    month_label       TEXT NOT NULL,
    quarter_num       INTEGER NOT NULL CHECK (quarter_num BETWEEN 1 AND 4),
    year_num          INTEGER NOT NULL CHECK (year_num >= 2020),
    day_of_week       INTEGER NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
    is_weekend        INTEGER NOT NULL DEFAULT 0 CHECK (is_weekend IN (0, 1)),
    season_name       TEXT NOT NULL,
    seasonality_index REAL NOT NULL CHECK (seasonality_index > 0)
);

CREATE TABLE dim_channel (
    channel_id    INTEGER PRIMARY KEY,
    channel_name  TEXT NOT NULL UNIQUE,
    channel_type  TEXT NOT NULL,
    description   TEXT
);

CREATE TABLE fact_price (
    price_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    hotel_id            INTEGER NOT NULL REFERENCES dim_hotel(hotel_id) ON DELETE RESTRICT,
    room_type_id        INTEGER NOT NULL REFERENCES dim_room(room_type_id) ON DELETE RESTRICT,
    observed_date_id    INTEGER NOT NULL REFERENCES dim_date(date_id) ON DELETE RESTRICT,
    stay_date_id        INTEGER NOT NULL REFERENCES dim_date(date_id) ON DELETE RESTRICT,
    channel_id          INTEGER NOT NULL REFERENCES dim_channel(channel_id) ON DELETE RESTRICT,
    guest_count         INTEGER NOT NULL DEFAULT 2 CHECK (guest_count > 0),
    observed_price_vnd  REAL NOT NULL CHECK (observed_price_vnd > 0),
    tax_fee_vnd         REAL NOT NULL DEFAULT 0 CHECK (tax_fee_vnd >= 0),
    cancellation_policy TEXT NOT NULL DEFAULT 'Miễn phí hủy trước 24h',
    is_simulated        INTEGER NOT NULL DEFAULT 1 CHECK (is_simulated IN (0, 1)),
    created_at          TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (hotel_id, room_type_id, observed_date_id, stay_date_id, channel_id)
);

CREATE TABLE fact_performance (
    performance_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    hotel_id           INTEGER NOT NULL REFERENCES dim_hotel(hotel_id) ON DELETE RESTRICT,
    period_date_id     INTEGER NOT NULL REFERENCES dim_date(date_id) ON DELETE RESTRICT,
    available_rooms    INTEGER NOT NULL CHECK (available_rooms > 0),
    sold_rooms         INTEGER NOT NULL CHECK (sold_rooms >= 0 AND sold_rooms <= available_rooms),
    room_revenue_vnd   REAL NOT NULL CHECK (room_revenue_vnd >= 0),
    operating_cost_vnd REAL NOT NULL DEFAULT 0 CHECK (operating_cost_vnd >= 0),
    occupancy_rate_pct REAL NOT NULL CHECK (occupancy_rate_pct BETWEEN 0 AND 100),
    adr_vnd            REAL NOT NULL CHECK (adr_vnd >= 0),
    revpar_vnd         REAL NOT NULL CHECK (revpar_vnd >= 0),
    is_simulated       INTEGER NOT NULL DEFAULT 1 CHECK (is_simulated IN (0, 1)),
    created_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (hotel_id, period_date_id)
);

CREATE TABLE etl_import_log (
    log_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id     INTEGER REFERENCES dim_channel(channel_id) ON DELETE SET NULL,
    file_name      TEXT NOT NULL,
    imported_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_rows     INTEGER NOT NULL DEFAULT 0 CHECK (total_rows >= 0),
    valid_rows     INTEGER NOT NULL DEFAULT 0 CHECK (valid_rows >= 0),
    duplicate_rows INTEGER NOT NULL DEFAULT 0 CHECK (duplicate_rows >= 0),
    invalid_rows   INTEGER NOT NULL DEFAULT 0 CHECK (invalid_rows >= 0),
    status         TEXT NOT NULL CHECK (status IN ('SUCCESS', 'PARTIAL', 'FAILED')),
    notes          TEXT
);

CREATE INDEX idx_dim_hotel_city_stars ON dim_hotel (city, star_rating);
CREATE INDEX idx_dim_date_year_month ON dim_date (year_num, month_num);
CREATE INDEX idx_fact_price_hotel_date ON fact_price (hotel_id, stay_date_id);
CREATE INDEX idx_fact_price_room_date ON fact_price (room_type_id, stay_date_id);
CREATE INDEX idx_fact_price_channel ON fact_price (channel_id);
CREATE INDEX idx_fact_perf_period ON fact_performance (period_date_id, hotel_id);
