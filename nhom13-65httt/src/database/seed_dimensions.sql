-- =============================================================================
-- seed_dimensions.sql: Dữ liệu giả lập chuẩn hóa cho các bảng chiều (Dimensions)
-- =============================================================================
-- Đề tài     : Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp thu thập
--              dữ liệu tự động, AI phân loại và dự báo, trực quan hóa Superset
-- Nhóm       : nhom13-65httt (Lớp 65HTTT - Học phần HTKDTM)
-- Người tạo  : Nguyễn Thị Khanh (MSV: 2351160531)
-- Cơ sở dữ liệu: PostgreSQL 16 (Star Schema - schema public)
--
-- Các bảng chiều được khởi tạo (đồng bộ 100% với 02_warehouse_star_schema.sql):
--   1. dim_category : 20 danh mục thu/chi thực tế tại Việt Nam (phân cấp 2 tầng)
--   2. dim_account  : 8 tài khoản (Ngân hàng, Ví điện tử, Tiền mặt, Thẻ tín dụng)
--   3. dim_merchant : 20 đơn vị thụ hưởng/đối tác phổ biến tại Việt Nam
--   4. dim_date     : Dải thời gian liên tục theo giờ từ 2025-01-01 đến 2027-12-31
--                     (26.280 bản ghi - phục vụ phân tích Giờ/Tuần/Tháng/Quý/Năm)
--
-- Lưu ý:
--   - Toàn bộ câu lệnh dùng `INSERT INTO ... ON CONFLICT DO NOTHING` kết hợp
--     đồng bộ `setval()` để có thể chạy lại nhiều lần không báo lỗi trùng khóa.
--   - Giữ nguyên bộ khóa nền (ID 1..15 của dim_category, 1..4 của dim_account,
--     1..10 của dim_merchant) tương thích hoàn toàn với dữ liệu mẫu hiện có.
-- =============================================================================

BEGIN;

-- =============================================================================
-- 0. ĐẢM BẢO TÀI KHOẢN DEMO MẶC ĐỊNH (USER_ID = 1) KHI ĐÃ CÓ BẢNG USERS
--    Tương thích khóa ngoại dim_account.user_id -> users(user_id) của 05_multi_user_and_chat.sql
-- =============================================================================
DO $$
BEGIN
    IF to_regclass('public.users') IS NOT NULL THEN
        INSERT INTO users (user_id, email, password_hash, full_name, is_active)
        VALUES (1, 'demo@finance.local', 'PENDING_INIT', 'Tài khoản Demo (Nhóm 13)', TRUE)
        ON CONFLICT (email) DO NOTHING;

        PERFORM setval(
            'users_user_id_seq',
            GREATEST((SELECT COALESCE(MAX(user_id), 1) FROM users), 1)
        );
    END IF;
END $$;

-- =============================================================================
-- 1. BẢNG CHIỀU DANH MỤC THU / CHI (DIM_CATEGORY)
-- Ràng buộc: category_type IN ('INCOME', 'EXPENSE')
-- =============================================================================
INSERT INTO dim_category (
    category_id,
    category_name,
    parent_category,
    category_type,
    monthly_budget,
    icon,
    is_active
)
VALUES
    -- Nhóm Thiết yếu (Needs - 50%)
    (1,  'Ăn uống & Cà phê',                        'Thiết yếu',          'EXPENSE', 4000000.00, 'utensils',          TRUE),
    (2,  'Tiền thuê nhà & Phòng trọ',               'Thiết yếu',          'EXPENSE', 3500000.00, 'home',              TRUE),
    (3,  'Điện nước & Internet',                    'Thiết yếu',          'EXPENSE',  800000.00, 'bolt',              TRUE),
    (4,  'Xăng xe & Đi lại',                        'Thiết yếu',          'EXPENSE',  600000.00, 'gas-pump',          TRUE),
    (5,  'Chăm sóc sức khỏe & Y tế',                'Thiết yếu',          'EXPENSE',  500000.00, 'medkit',            TRUE),
    (16, 'Học tập & Phát triển bản thân',           'Thiết yếu',          'EXPENSE', 1000000.00, 'graduation-cap',    TRUE),

    -- Nhóm Linh hoạt (Wants - 30%)
    (6,  'Mua sắm & Đồ dùng',                       'Linh hoạt',          'EXPENSE', 1500000.00, 'shopping-bag',      TRUE),
    (7,  'Giải trí & Phim ảnh',                     'Linh hoạt',          'EXPENSE',  800000.00, 'film',              TRUE),
    (8,  'Gặp gỡ bạn bè & Tiệc tùng',               'Linh hoạt',          'EXPENSE', 1200000.00, 'beer',              TRUE),
    (9,  'Du lịch & Nghỉ dưỡng',                    'Linh hoạt',          'EXPENSE', 1000000.00, 'plane',             TRUE),
    (17, 'Dịch vụ số & Đăng ký định kỳ',            'Linh hoạt',          'EXPENSE',  400000.00, 'cloud',             TRUE),
    (18, 'Hiếu hỉ & Quà tặng',                      'Linh hoạt',          'EXPENSE',  700000.00, 'gift',              TRUE),

    -- Nhóm Tiết kiệm & Đầu tư (Savings - 20%)
    (10, 'Quỹ tiết kiệm dự phòng',                  'Tiết kiệm / Đầu tư', 'EXPENSE', 2000000.00, 'piggy-bank',        TRUE),
    (11, 'Chứng khoán & Tích lũy',                  'Tiết kiệm / Đầu tư', 'EXPENSE', 1500000.00, 'chart-line',        TRUE),

    -- Nhóm Thu nhập (Income)
    (12, 'Lương cố định hàng tháng',                'Thu nhập',           'INCOME',        0.00, 'money-bill-wave',   TRUE),
    (13, 'Thưởng & Thu nhập ngoài (Freelance)',     'Thu nhập',           'INCOME',        0.00, 'award',             TRUE),
    (14, 'Lãi tiền gửi & Cổ tức',                   'Thu nhập',           'INCOME',        0.00, 'hand-holding-usd',  TRUE),
    (19, 'Hoàn tiền & Khuyến mãi (Cashback)',       'Thu nhập',           'INCOME',        0.00, 'percent',           TRUE),
    (20, 'Thu nhập kinh doanh & Bán hàng',          'Thu nhập',           'INCOME',        0.00, 'store',             TRUE),

    -- Giao dịch chuyển tiền nội bộ (được lọc bỏ bằng is_internal_transfer = FALSE)
    (15, 'Chuyển tiền nội bộ giữa các ví',          'Khác',               'EXPENSE',       0.00, 'exchange-alt',      TRUE)
ON CONFLICT (category_id) DO NOTHING;

SELECT setval(
    'dim_category_category_id_seq',
    GREATEST((SELECT COALESCE(MAX(category_id), 1) FROM dim_category), 1)
);


-- =============================================================================
-- 2. BẢNG CHIỀU TÀI KHOẢN & VÍ (DIM_ACCOUNT)
-- Ràng buộc: account_type IN ('BANK', 'EWALLET', 'CASH', 'CREDIT')
-- Lưu ý: Cột user_id (nếu đã áp dụng 05_multi_user_and_chat.sql) tự nhận DEFAULT 1
-- =============================================================================
INSERT INTO dim_account (
    account_id,
    account_name,
    bank_name,
    account_number_mask,
    account_type,
    currency,
    is_active
)
VALUES
    -- Tài khoản ngân hàng
    (1, 'Vietcombank Digibank (Chính)',       'VCB',         '****1234', 'BANK',    'VND', TRUE),
    (2, 'MB Bank Quân Đội (Lương)',           'MBBank',      '****5678', 'BANK',    'VND', TRUE),
    (5, 'Techcombank Thanh toán (Sinh hoạt)', 'Techcombank', '****4321', 'BANK',    'VND', TRUE),

    -- Ví điện tử
    (3, 'Ví Điện Tử MoMo',                    'MoMo',        '****9999', 'EWALLET', 'VND', TRUE),
    (6, 'Ví Điện Tử ZaloPay',                 'ZaloPay',     '****6789', 'EWALLET', 'VND', TRUE),
    (7, 'Ví Điện Tử ShopeePay',               'ShopeePay',   '****2468', 'EWALLET', 'VND', TRUE),

    -- Tiền mặt & Thẻ tín dụng
    (4, 'Tiền mặt cá nhân',                   'CASH',        'N/A',      'CASH',    'VND', TRUE),
    (8, 'Thẻ Tín Dụng VIB Online Plus',       'VIB',         '****8888', 'CREDIT',  'VND', TRUE)
ON CONFLICT (account_id) DO NOTHING;

SELECT setval(
    'dim_account_account_id_seq',
    GREATEST((SELECT COALESCE(MAX(account_id), 1) FROM dim_account), 1)
);


-- =============================================================================
-- 3. BẢNG CHIỀU ĐƠN VỊ THỤ HƯỞNG (DIM_MERCHANT)
-- Khóa ngoại: default_category_id REFERENCES dim_category(category_id)
-- =============================================================================
INSERT INTO dim_merchant (
    merchant_id,
    merchant_name,
    standard_name,
    default_category_id,
    website
)
VALUES
    (1,  'Shopee',                                  'CÔNG TY TNHH SHOPEE',                                           6,  'https://shopee.vn'),
    (2,  'Lazada',                                  'CÔNG TY TNHH RECESS',                                           6,  'https://lazada.vn'),
    (3,  'Grab',                                    'CÔNG TY TNHH GRAB (VIỆT NAM)',                                  4,  'https://grab.com'),
    (4,  'Highlands Coffee',                        'CÔNG TY CỔ PHẦN DỊCH VỤ CÀ PHÊ CAO NGUYÊN',                     1,  'https://highlandscoffee.com.vn'),
    (5,  'Phúc Long Coffee & Tea',                  'CÔNG TY CỔ PHẦN PHÚC LONG HERITAGE',                            1,  'https://phuclong.com.vn'),
    (6,  'WinMart / WinMart+',                      'CÔNG TY CỔ PHẦN DỊCH VỤ THƯƠNG MẠI TỔNG HỢP WINCOMMERCE',       1,  'https://winmart.vn'),
    (7,  'CGV Cinemas',                             'CÔNG TY TNHH CJ CGV VIỆT NAM',                                  7,  'https://cgv.vn'),
    (8,  'Chủ nhà trọ (Bác Hùng)',                  'Thanh toán tiền thuê nhà định kỳ',                              2,  NULL),
    (9,  'Điện lực EVN',                            'TỔNG CÔNG TY ĐIỆN LỰC VIỆT NAM (EVN)',                          3,  'https://evn.com.vn'),
    (10, 'Công ty Công nghệ Alpha (Nhà tuyển dụng)','CÔNG TY CỔ PHẦN CÔNG NGHỆ ALPHA (Trả lương)',                  12,  NULL),
    (11, 'Circle K',                                'CÔNG TY TNHH VÒNG TRÒN ĐỎ (CIRCLE K VIỆT NAM)',                 1,  'https://circlek.com.vn'),
    (12, 'Bách Hóa Xanh',                           'CÔNG TY CỔ PHẦN THƯƠNG MẠI BÁCH HÓA XANH',                      1,  'https://bachhoaxanh.com'),
    (13, 'Petrolimex',                              'TẬP ĐOÀN XĂNG DẦU VIỆT NAM (PETROLIMEX)',                       4,  'https://petrolimex.com.vn'),
    (14, 'Xanh SM',                                 'CÔNG TY CỔ PHẦN DI CHUYỂN XANH VÀ THÔNG MINH GSM',              4,  'https://xanhsm.com'),
    (15, 'Pharmacity',                              'CÔNG TY CỔ PHẦN DƯỢC PHẨM PHARMACITY',                          5,  'https://pharmacity.vn'),
    (16, 'FPT Telecom',                             'CÔNG TY CỔ PHẦN VIỄN THÔNG FPT',                                3,  'https://fpt.vn'),
    (17, 'TikTok Shop',                             'CÔNG TY TNHH TIKTOK VIỆT NAM (TIKTOK SHOP)',                    6,  'https://shop.tiktok.com'),
    (18, 'Netflix / Spotify',                       'Dịch vụ giải trí trực tuyến định kỳ (Streaming)',              17,  'https://netflix.com'),
    (19, 'Coursera / Udemy',                        'Nền tảng học trực tuyến & khóa học chuyên môn',                16,  'https://coursera.org'),
    (20, 'TCBS / Chứng khoán SSI',                  'Tài khoản đầu tư tích lũy & quỹ mở cá nhân',                   11,  'https://tcbs.com.vn')
ON CONFLICT (merchant_id) DO NOTHING;

SELECT setval(
    'dim_merchant_merchant_id_seq',
    GREATEST((SELECT COALESCE(MAX(merchant_id), 1) FROM dim_merchant), 1)
);


-- =============================================================================
-- 4. BẢNG CHIỀU THỜI GIAN (DIM_DATE)
-- Sinh liên tục theo từng giờ từ 2025-01-01 00:00 đến 2027-12-31 23:00 (3 năm)
-- Phục vụ phân tích đa chiều: Khung giờ (Heatmap), Thứ, Tuần, Tháng, Quý, Năm.
-- Quy ước khóa tự nhiên: date_id = YYYYMMDDHH (INT, <= 2027123123)
-- Quy ước day_of_week  : 1 = Chủ Nhật, 2 = Thứ Hai ... 7 = Thứ Bảy
-- =============================================================================
INSERT INTO dim_date (
    date_id,
    full_date,
    year,
    quarter,
    month,
    day,
    hour,
    day_of_week,
    day_name,
    is_weekend
)
SELECT
    (TO_CHAR(ts, 'YYYYMMDD') || LPAD(EXTRACT(HOUR FROM ts)::TEXT, 2, '0'))::INT AS date_id,
    ts::DATE AS full_date,
    EXTRACT(YEAR FROM ts)::INT AS year,
    EXTRACT(QUARTER FROM ts)::INT AS quarter,
    EXTRACT(MONTH FROM ts)::INT AS month,
    EXTRACT(DAY FROM ts)::INT AS day,
    EXTRACT(HOUR FROM ts)::INT AS hour,
    EXTRACT(DOW FROM ts)::INT + 1 AS day_of_week,
    CASE EXTRACT(DOW FROM ts)::INT
        WHEN 0 THEN 'Chủ Nhật'
        WHEN 1 THEN 'Thứ Hai'
        WHEN 2 THEN 'Thứ Ba'
        WHEN 3 THEN 'Thứ Tư'
        WHEN 4 THEN 'Thứ Năm'
        WHEN 5 THEN 'Thứ Sáu'
        WHEN 6 THEN 'Thứ Bảy'
    END AS day_name,
    (EXTRACT(DOW FROM ts)::INT IN (0, 6)) AS is_weekend
FROM generate_series(
    '2025-01-01 00:00:00'::TIMESTAMP,
    '2027-12-31 23:00:00'::TIMESTAMP,
    '1 hour'::INTERVAL
) AS ts
ON CONFLICT (date_id) DO NOTHING;

COMMIT;
