-- =============================================================================
-- seed_facts_ai.sql: Dữ liệu giao dịch mẫu & kết quả AI giả lập (Facts & AI)
-- =============================================================================
-- Đề tài     : Hệ thống Quản lý Tài chính Cá nhân Thông minh tích hợp thu thập
--              dữ liệu tự động, AI phân loại và dự báo, trực quan hóa Superset
-- Nhóm       : nhom13-65httt (Lớp 65HTTT - Học phần HTKDTM)
-- Người tạo  : Nguyễn Thị Khanh (MSV: 2351160531)
-- Cơ sở dữ liệu: PostgreSQL 16 (Star Schema - schema public)
--
-- Điều kiện tiên quyết:
--   Chạy sau 02_warehouse_star_schema.sql, 03_dedup_and_logs.sql và
--   seed_dimensions.sql (để đảm bảo đủ khóa ngoại dim_date, dim_category,
--   dim_account, dim_merchant).
--
-- Quy mô & đặc trưng dữ liệu kiểm thử BI (6 tháng: 06/2026 - 11/2026 + Dự báo 12/2026):
--   1. fact_transactions (156 bản ghi):
--      - 18 giao dịch thu nhập định kỳ & thưởng/cashback (INCOME, amount > 0)
--      - 36 giao dịch chi cố định hàng tháng (nhà, điện nước, tiết kiệm, dịch vụ số)
--      - 86 giao dịch chi tiêu sinh hoạt/mua sắm đa khung giờ & cuối tuần (Heatmap)
--      -  6 giao dịch chuyển tiền nội bộ (TRANSFER, is_internal_transfer = TRUE)
--      - 10 giao dịch chi tiêu tăng đột biến gắn cờ bất thường (is_anomaly = TRUE,
--         anomaly_score 0.72 -> 0.97) để kiểm thử Dashboard 03 & Alerts
--   2. ai_spending_forecast (45 bản ghi chuỗi thời gian ngày):
--      - 15 ngày đối chiếu (2026-11-16 -> 2026-11-30) trùng kỳ thực tế (tính MAPE)
--      - 30 ngày dự báo tương lai (2026-12-01 -> 2026-12-30) kèm khoảng tin cậy 95%
--   3. Idempotent 100%: dùng WHERE NOT EXISTS theo reference_code / (forecast_date,
--      category_id, model_version) để chạy lại nhiều lần không sinh trùng dữ liệu.
-- =============================================================================

BEGIN;

-- =============================================================================
-- 1. GIAO DỊCH THU NHẬP ĐỊNH KỲ & THU NHẬP PHỤ (18 BẢN GHI: 06/2026 - 11/2026)
-- =============================================================================
INSERT INTO fact_transactions (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
SELECT
    v.date_id, v.category_id, v.account_id, v.merchant_id,
    v.amount, v.direction, v.raw_description, v.clean_description,
    v.is_internal_transfer, v.is_anomaly, v.anomaly_score,
    v.reference_code, v.source_type
FROM (
    VALUES
        -- Tháng 06/2026
        (2026060509, 12, 2, 10,  18500000.00, 'INCOME', 'MBBANK FT26060501 CONG TY ALPHA TRA LUONG T06/2026',          'Lương cố định tháng 06/2026',                   FALSE, FALSE, 0.0200, 'SEED26-INC-001', 'EMAIL'),
        (2026061815, 13, 1, NULL, 3200000.00, 'INCOME', 'VCB IBFT FREELANCE BI DASHBOARD PHASE 1',                     'Thu nhập Freelance thiết kế BI đợt 1',          FALSE, FALSE, 0.0800, 'SEED26-INC-002', 'CSV'),
        (2026062817, 14, 2, NULL,  185000.00, 'INCOME', 'MBBANK TRA LAI TIEN GUI KHONG KY HAN T06',                    'Lãi tiền gửi ngân hàng tháng 06',               FALSE, FALSE, 0.0100, 'SEED26-INC-003', 'EMAIL'),

        -- Tháng 07/2026
        (2026070509, 12, 2, 10,  18500000.00, 'INCOME', 'MBBANK FT26070501 CONG TY ALPHA TRA LUONG T07/2026',          'Lương cố định tháng 07/2026',                   FALSE, FALSE, 0.0200, 'SEED26-INC-004', 'EMAIL'),
        (2026072014, 13, 1, NULL, 2800000.00, 'INCOME', 'VCB IBFT THUONG HOAN THANH DU AN Q2',                         'Thưởng dự án quý 2',                            FALSE, FALSE, 0.0700, 'SEED26-INC-005', 'CSV'),
        (2026072916, 19, 8, NULL,  240000.00, 'INCOME', 'VIB CASHBACK HOAN TIEN CHI TIEU THE TIN DUNG T07',            'Hoàn tiền Cashback thẻ tín dụng VIB T07',       FALSE, FALSE, 0.0300, 'SEED26-INC-006', 'PDF'),

        -- Tháng 08/2026
        (2026080509, 12, 2, 10,  19000000.00, 'INCOME', 'MBBANK FT26080501 CONG TY ALPHA TRA LUONG T08/2026',          'Lương cố định tháng 08/2026',                   FALSE, FALSE, 0.0200, 'SEED26-INC-007', 'EMAIL'),
        (2026081611, 13, 1, NULL, 4100000.00, 'INCOME', 'VCB IBFT FREELANCE DATA PIPELINE ETL',                        'Thu nhập Freelance tối ưu ETL',                 FALSE, FALSE, 0.0900, 'SEED26-INC-008', 'CSV'),
        (2026082818, 14, 2, NULL,  210000.00, 'INCOME', 'MBBANK TRA LAI TIEN GUI TIET KIEM T08',                       'Lãi tiền gửi tiết kiệm tháng 08',               FALSE, FALSE, 0.0100, 'SEED26-INC-009', 'EMAIL'),

        -- Tháng 09/2026
        (2026090509, 12, 2, 10,  19000000.00, 'INCOME', 'MBBANK FT26090501 CONG TY ALPHA TRA LUONG T09/2026',          'Lương cố định tháng 09/2026',                   FALSE, FALSE, 0.0200, 'SEED26-INC-010', 'EMAIL'),
        (2026091416, 20, 1, NULL, 2600000.00, 'INCOME', 'VCB NHAN TIEN BAN HANG ONLINE T09',                           'Thu nhập bán hàng online phụ',                  FALSE, FALSE, 0.0600, 'SEED26-INC-011', 'CSV'),
        (2026092917, 19, 3, NULL,  150000.00, 'INCOME', 'MOMO HOAN TIEN CHUONG TRINH KHUYEN MAI T09',                  'Hoàn tiền khuyến mãi Ví MoMo T09',              FALSE, FALSE, 0.0200, 'SEED26-INC-012', 'EMAIL'),

        -- Tháng 10/2026
        (2026100509, 12, 2, 10,  19500000.00, 'INCOME', 'MBBANK FT26100501 CONG TY ALPHA TRA LUONG T10/2026',          'Lương cố định tháng 10/2026',                   FALSE, FALSE, 0.0200, 'SEED26-INC-013', 'EMAIL'),
        (2026101915, 13, 1, NULL, 3800000.00, 'INCOME', 'VCB IBFT THUONG HIEU SUAT QUY 3/2026',                        'Thưởng hiệu suất quý 3/2026',                   FALSE, FALSE, 0.0800, 'SEED26-INC-014', 'CSV'),
        (2026103017, 14, 2, NULL,  290000.00, 'INCOME', 'TCBS CO TUC & LAI TICH LUY T10/2026',                         'Lãi tích lũy & cổ tức tháng 10',                FALSE, FALSE, 0.0300, 'SEED26-INC-015', 'PDF'),

        -- Tháng 11/2026
        (2026110509, 12, 2, 10,  19500000.00, 'INCOME', 'MBBANK FT26110501 CONG TY ALPHA TRA LUONG T11/2026',          'Lương cố định tháng 11/2026',                   FALSE, FALSE, 0.0200, 'SEED26-INC-016', 'EMAIL'),
        (2026111514, 13, 1, NULL, 3500000.00, 'INCOME', 'VCB IBFT FREELANCE SUPERSET DASHBOARD T11',                   'Thu nhập Freelance Apache Superset T11',        FALSE, FALSE, 0.0700, 'SEED26-INC-017', 'CSV'),
        (2026112817, 19, 8, NULL,  275000.00, 'INCOME', 'VIB CASHBACK HOAN TIEN THE TIN DUNG T11',                     'Hoàn tiền Cashback thẻ VIB tháng 11',           FALSE, FALSE, 0.0200, 'SEED26-INC-018', 'EMAIL')
) AS v (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
WHERE NOT EXISTS (
    SELECT 1 FROM fact_transactions ft WHERE ft.reference_code = v.reference_code
);


-- =============================================================================
-- 2. GIAO DỊCH CHI CỐ ĐỊNH HÀNG THÁNG (36 BẢN GHI: 6 KHOẢN x 6 THÁNG)
--    Tiền thuê nhà, Điện EVN, Internet FPT, Tiết kiệm dự phòng, Đầu tư TCBS, Streaming
-- =============================================================================
INSERT INTO fact_transactions (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
SELECT
    v.date_id, v.category_id, v.account_id, v.merchant_id,
    v.amount, v.direction, v.raw_description, v.clean_description,
    v.is_internal_transfer, v.is_anomaly, v.anomaly_score,
    v.reference_code, v.source_type
FROM (
    VALUES
        -- Tháng 06/2026
        (2026060110, 2,  1,  8, -3500000.00, 'EXPENSE', 'VCB CK TIEN PHONG TRO THANG 06 BAC HUNG',          'Tiền thuê nhà tháng 06/2026',          FALSE, FALSE, 0.0300, 'SEED26-FIX-001', 'EMAIL'),
        (2026061014, 3,  3,  9,  -540000.00, 'EXPENSE', 'MOMO THANH TOAN HOA DON DIEN EVN T06',             'Hóa đơn điện sinh hoạt EVN T06',       FALSE, FALSE, 0.0400, 'SEED26-FIX-002', 'EMAIL'),
        (2026061119, 3,  3, 16,  -250000.00, 'EXPENSE', 'MOMO CUOC INTERNET FPT TELECOM T06',               'Cước Internet FPT Telecom T06',        FALSE, FALSE, 0.0200, 'SEED26-FIX-003', 'EMAIL'),
        (2026060610, 10, 2, NULL,-2000000.00,'EXPENSE', 'MBBANK TRICH QUY TIET KIEM DU PHONG T06',          'Gửi quỹ tiết kiệm dự phòng T06',       FALSE, FALSE, 0.0200, 'SEED26-FIX-004', 'CSV'),
        (2026060711, 11, 1, 20, -1500000.00, 'EXPENSE', 'VCB NOP TIEN CHUNG KHOAN TCBS TICH LUY T06',       'Đầu tư tích lũy chứng khoán TCBS T06', FALSE, FALSE, 0.0300, 'SEED26-FIX-005', 'CSV'),
        (2026061520, 17, 8, 18,  -260000.00, 'EXPENSE', 'VIB POS NETFLIX & SPOTIFY PREMIUM T06',            'Gói Netflix & Spotify định kỳ T06',    FALSE, FALSE, 0.0200, 'SEED26-FIX-006', 'PDF'),

        -- Tháng 07/2026
        (2026070110, 2,  1,  8, -3500000.00, 'EXPENSE', 'VCB CK TIEN PHONG TRO THANG 07 BAC HUNG',          'Tiền thuê nhà tháng 07/2026',          FALSE, FALSE, 0.0300, 'SEED26-FIX-007', 'EMAIL'),
        (2026071014, 3,  3,  9,  -615000.00, 'EXPENSE', 'MOMO THANH TOAN HOA DON DIEN EVN T07',             'Hóa đơn điện sinh hoạt EVN T07',       FALSE, FALSE, 0.0600, 'SEED26-FIX-008', 'EMAIL'),
        (2026071119, 3,  3, 16,  -250000.00, 'EXPENSE', 'MOMO CUOC INTERNET FPT TELECOM T07',               'Cước Internet FPT Telecom T07',        FALSE, FALSE, 0.0200, 'SEED26-FIX-009', 'EMAIL'),
        (2026070610, 10, 2, NULL,-2000000.00,'EXPENSE', 'MBBANK TRICH QUY TIET KIEM DU PHONG T07',          'Gửi quỹ tiết kiệm dự phòng T07',       FALSE, FALSE, 0.0200, 'SEED26-FIX-010', 'CSV'),
        (2026070711, 11, 1, 20, -1500000.00, 'EXPENSE', 'VCB NOP TIEN CHUNG KHOAN TCBS TICH LUY T07',       'Đầu tư tích lũy chứng khoán TCBS T07', FALSE, FALSE, 0.0300, 'SEED26-FIX-011', 'CSV'),
        (2026071520, 17, 8, 18,  -260000.00, 'EXPENSE', 'VIB POS NETFLIX & SPOTIFY PREMIUM T07',            'Gói Netflix & Spotify định kỳ T07',    FALSE, FALSE, 0.0200, 'SEED26-FIX-012', 'PDF'),

        -- Tháng 08/2026
        (2026080110, 2,  1,  8, -3500000.00, 'EXPENSE', 'VCB CK TIEN PHONG TRO THANG 08 BAC HUNG',          'Tiền thuê nhà tháng 08/2026',          FALSE, FALSE, 0.0300, 'SEED26-FIX-013', 'EMAIL'),
        (2026081014, 3,  3,  9,  -590000.00, 'EXPENSE', 'MOMO THANH TOAN HOA DON DIEN EVN T08',             'Hóa đơn điện sinh hoạt EVN T08',       FALSE, FALSE, 0.0500, 'SEED26-FIX-014', 'EMAIL'),
        (2026081119, 3,  3, 16,  -250000.00, 'EXPENSE', 'MOMO CUOC INTERNET FPT TELECOM T08',               'Cước Internet FPT Telecom T08',        FALSE, FALSE, 0.0200, 'SEED26-FIX-015', 'EMAIL'),
        (2026080610, 10, 2, NULL,-2000000.00,'EXPENSE', 'MBBANK TRICH QUY TIET KIEM DU PHONG T08',          'Gửi quỹ tiết kiệm dự phòng T08',       FALSE, FALSE, 0.0200, 'SEED26-FIX-016', 'CSV'),
        (2026080711, 11, 1, 20, -1500000.00, 'EXPENSE', 'VCB NOP TIEN CHUNG KHOAN TCBS TICH LUY T08',       'Đầu tư tích lũy chứng khoán TCBS T08', FALSE, FALSE, 0.0300, 'SEED26-FIX-017', 'CSV'),
        (2026081520, 17, 8, 18,  -260000.00, 'EXPENSE', 'VIB POS NETFLIX & SPOTIFY PREMIUM T08',            'Gói Netflix & Spotify định kỳ T08',    FALSE, FALSE, 0.0200, 'SEED26-FIX-018', 'PDF'),

        -- Tháng 09/2026
        (2026090110, 2,  1,  8, -3500000.00, 'EXPENSE', 'VCB CK TIEN PHONG TRO THANG 09 BAC HUNG',          'Tiền thuê nhà tháng 09/2026',          FALSE, FALSE, 0.0300, 'SEED26-FIX-019', 'EMAIL'),
        (2026091014, 3,  3,  9,  -510000.00, 'EXPENSE', 'MOMO THANH TOAN HOA DON DIEN EVN T09',             'Hóa đơn điện sinh hoạt EVN T09',       FALSE, FALSE, 0.0400, 'SEED26-FIX-020', 'EMAIL'),
        (2026091119, 3,  3, 16,  -250000.00, 'EXPENSE', 'MOMO CUOC INTERNET FPT TELECOM T09',               'Cước Internet FPT Telecom T09',        FALSE, FALSE, 0.0200, 'SEED26-FIX-021', 'EMAIL'),
        (2026090610, 10, 2, NULL,-2000000.00,'EXPENSE', 'MBBANK TRICH QUY TIET KIEM DU PHONG T09',          'Gửi quỹ tiết kiệm dự phòng T09',       FALSE, FALSE, 0.0200, 'SEED26-FIX-022', 'CSV'),
        (2026090711, 11, 1, 20, -1500000.00, 'EXPENSE', 'VCB NOP TIEN CHUNG KHOAN TCBS TICH LUY T09',       'Đầu tư tích lũy chứng khoán TCBS T09', FALSE, FALSE, 0.0300, 'SEED26-FIX-023', 'CSV'),
        (2026091520, 17, 8, 18,  -260000.00, 'EXPENSE', 'VIB POS NETFLIX & SPOTIFY PREMIUM T09',            'Gói Netflix & Spotify định kỳ T09',    FALSE, FALSE, 0.0200, 'SEED26-FIX-024', 'PDF'),

        -- Tháng 10/2026
        (2026100110, 2,  1,  8, -3500000.00, 'EXPENSE', 'VCB CK TIEN PHONG TRO THANG 10 BAC HUNG',          'Tiền thuê nhà tháng 10/2026',          FALSE, FALSE, 0.0300, 'SEED26-FIX-025', 'EMAIL'),
        (2026101014, 3,  3,  9,  -480000.00, 'EXPENSE', 'MOMO THANH TOAN HOA DON DIEN EVN T10',             'Hóa đơn điện sinh hoạt EVN T10',       FALSE, FALSE, 0.0300, 'SEED26-FIX-026', 'EMAIL'),
        (2026101119, 3,  3, 16,  -250000.00, 'EXPENSE', 'MOMO CUOC INTERNET FPT TELECOM T10',               'Cước Internet FPT Telecom T10',        FALSE, FALSE, 0.0200, 'SEED26-FIX-027', 'EMAIL'),
        (2026100610, 10, 2, NULL,-2000000.00,'EXPENSE', 'MBBANK TRICH QUY TIET KIEM DU PHONG T10',          'Gửi quỹ tiết kiệm dự phòng T10',       FALSE, FALSE, 0.0200, 'SEED26-FIX-028', 'CSV'),
        (2026100711, 11, 1, 20, -1500000.00, 'EXPENSE', 'VCB NOP TIEN CHUNG KHOAN TCBS TICH LUY T10',       'Đầu tư tích lũy chứng khoán TCBS T10', FALSE, FALSE, 0.0300, 'SEED26-FIX-029', 'CSV'),
        (2026101520, 17, 8, 18,  -260000.00, 'EXPENSE', 'VIB POS NETFLIX & SPOTIFY PREMIUM T10',            'Gói Netflix & Spotify định kỳ T10',    FALSE, FALSE, 0.0200, 'SEED26-FIX-030', 'PDF'),

        -- Tháng 11/2026
        (2026110110, 2,  1,  8, -3500000.00, 'EXPENSE', 'VCB CK TIEN PHONG TRO THANG 11 BAC HUNG',          'Tiền thuê nhà tháng 11/2026',          FALSE, FALSE, 0.0300, 'SEED26-FIX-031', 'EMAIL'),
        (2026111014, 3,  3,  9,  -560000.00, 'EXPENSE', 'MOMO THANH TOAN HOA DON DIEN EVN T11',             'Hóa đơn điện sinh hoạt EVN T11',       FALSE, FALSE, 0.0400, 'SEED26-FIX-032', 'EMAIL'),
        (2026111119, 3,  3, 16,  -250000.00, 'EXPENSE', 'MOMO CUOC INTERNET FPT TELECOM T11',               'Cước Internet FPT Telecom T11',        FALSE, FALSE, 0.0200, 'SEED26-FIX-033', 'EMAIL'),
        (2026110610, 10, 2, NULL,-2000000.00,'EXPENSE', 'MBBANK TRICH QUY TIET KIEM DU PHONG T11',          'Gửi quỹ tiết kiệm dự phòng T11',       FALSE, FALSE, 0.0200, 'SEED26-FIX-034', 'CSV'),
        (2026110711, 11, 1, 20, -1500000.00, 'EXPENSE', 'VCB NOP TIEN CHUNG KHOAN TCBS TICH LUY T11',       'Đầu tư tích lũy chứng khoán TCBS T11', FALSE, FALSE, 0.0300, 'SEED26-FIX-035', 'CSV'),
        (2026111520, 17, 8, 18,  -260000.00, 'EXPENSE', 'VIB POS NETFLIX & SPOTIFY PREMIUM T11',            'Gói Netflix & Spotify định kỳ T11',    FALSE, FALSE, 0.0200, 'SEED26-FIX-036', 'PDF')
) AS v (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
WHERE NOT EXISTS (
    SELECT 1 FROM fact_transactions ft WHERE ft.reference_code = v.reference_code
);


-- =============================================================================
-- 3. GIAO DỊCH CHI TIÊU SINH HOẠT, ĂN UỐNG, ĐI LẠI, MUA SẮM, GIẢI TRÍ (86 BẢN GHI)
--    Phân bố đa dạng khung giờ (07h-23h) và thứ trong tuần để thể hiện rõ
--    Heatmap chi tiêu và tình trạng vượt trần ngân sách ở tháng 11/2026.
-- =============================================================================
INSERT INTO fact_transactions (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
SELECT
    v.date_id, v.category_id, v.account_id, v.merchant_id,
    v.amount, v.direction, v.raw_description, v.clean_description,
    v.is_internal_transfer, v.is_anomaly, v.anomaly_score,
    v.reference_code, v.source_type
FROM (
    VALUES
        -- Tháng 06/2026 (12 bản ghi)
        (2026060208, 1, 3,  4,  -65000.00, 'EXPENSE', 'MOMO HIGHLANDS COFFEE PHIN SUA DA',             'Cà phê sáng Highlands Coffee',             FALSE, FALSE, 0.0400, 'SEED26-VAR-001', 'TELEGRAM'),
        (2026060312, 1, 4,  6, -185000.00, 'EXPENSE', 'WINMART MUA THUC PHAM TRUA T06',                'Mua thực phẩm siêu thị WinMart',           FALSE, FALSE, 0.0500, 'SEED26-VAR-002', 'TELEGRAM'),
        (2026060407, 4, 3, 13,  -95000.00, 'EXPENSE', 'MOMO PETROLIMEX DO XANG XE MAY',                'Đổ xăng Petrolimex',                       FALSE, FALSE, 0.0300, 'SEED26-VAR-003', 'EMAIL'),
        (2026060620, 7, 6,  7, -240000.00, 'EXPENSE', 'ZALOPAY CGV CINEMAS 2 VE XEM PHIM',             'Xem phim cuối tuần tại CGV',               FALSE, FALSE, 0.0700, 'SEED26-VAR-004', 'EMAIL'),
        (2026060921, 6, 7,  1, -420000.00, 'EXPENSE', 'SHOPEEPAY THANH TOAN DON HANG SHOPEE 0609',     'Mua đồ gia dụng trên Shopee',              FALSE, FALSE, 0.1100, 'SEED26-VAR-005', 'CSV'),
        (2026061219, 8, 5, NULL,-380000.00,'EXPENSE', 'TCB QR LAU NUONG GAP GO BAN BE',                'Ăn lẩu nướng cùng bạn bè cuối tuần',       FALSE, FALSE, 0.0900, 'SEED26-VAR-006', 'EMAIL'),
        (2026061418, 1, 5, 12, -310000.00, 'EXPENSE', 'TCB BACH HOA XANH DI CHO TUAN',                 'Đi chợ thực phẩm tuần tại Bách Hóa Xanh',  FALSE, FALSE, 0.0600, 'SEED26-VAR-007', 'CSV'),
        (2026061708, 4, 3,  3,  -62000.00, 'EXPENSE', 'MOMO GRABBIKE DI LAM SANG',                     'Di chuyển GrabBike đi làm',                FALSE, FALSE, 0.0400, 'SEED26-VAR-008', 'EMAIL'),
        (2026062022, 6, 8, 17, -340000.00, 'EXPENSE', 'VIB TIKTOK SHOP MUA PHU KIEN CONG NGHE',        'Mua phụ kiện công nghệ TikTok Shop',       FALSE, FALSE, 0.1200, 'SEED26-VAR-009', 'PDF'),
        (2026062213, 5, 1, 15, -215000.00, 'EXPENSE', 'VCB PHARMACITY MUA VITAMIN & THUOC',            'Mua vitamin & thuốc cảm tại Pharmacity',   FALSE, FALSE, 0.0800, 'SEED26-VAR-010', 'TELEGRAM'),
        (2026062520, 1, 3,  5,  -78000.00, 'EXPENSE', 'MOMO PHUC LONG TRA SUA O LONG',                 'Trà sữa tối Phúc Long',                    FALSE, FALSE, 0.0500, 'SEED26-VAR-011', 'TELEGRAM'),
        (2026062715, 16,8, 19, -590000.00, 'EXPENSE', 'VIB COURSERA DATA ENGINEERING COURSE',          'Đăng ký khóa học Data Engineering',        FALSE, FALSE, 0.1000, 'SEED26-VAR-012', 'PDF'),

        -- Tháng 07/2026 (12 bản ghi)
        (2026070208, 1, 3,  4,  -69000.00, 'EXPENSE', 'MOMO HIGHLANDS COFFEE SANG',                    'Cà phê sáng Highlands Coffee',             FALSE, FALSE, 0.0400, 'SEED26-VAR-013', 'TELEGRAM'),
        (2026070419, 8, 5, NULL,-460000.00,'EXPENSE', 'TCB QR TIEC SINH NHAT BAN THAN',                'Tiệc sinh nhật bạn bè tối thứ 7',          FALSE, FALSE, 0.1100, 'SEED26-VAR-014', 'EMAIL'),
        (2026070721, 6, 7,  1, -510000.00, 'EXPENSE', 'SHOPEEPAY SALE 7/7 SHOPEE THOI TRANG',          'Săn sale 7/7 Shopee quần áo',              FALSE, FALSE, 0.1400, 'SEED26-VAR-015', 'CSV'),
        (2026070912, 1, 4, 11,  -85000.00, 'EXPENSE', 'CIRCLE K COM TRUA & NUOC SUOI',                 'Bữa trưa tiện lợi Circle K',               FALSE, FALSE, 0.0300, 'SEED26-VAR-016', 'TELEGRAM'),
        (2026071217, 4, 6, 14,  -88000.00, 'EXPENSE', 'ZALOPAY XANH SM TAXI DI CHUYEN',                'Di chuyển Xanh SM cuối tuần',              FALSE, FALSE, 0.0500, 'SEED26-VAR-017', 'EMAIL'),
        (2026071518, 1, 5,  6, -345000.00, 'EXPENSE', 'TCB WINMART MUA DO AN TUAN',                    'Mua thực phẩm tuần tại WinMart',           FALSE, FALSE, 0.0600, 'SEED26-VAR-018', 'CSV'),
        (2026071820, 7, 3,  7, -265000.00, 'EXPENSE', 'MOMO CGV CINEMAS VE & BONG NUOC',               'Xem phim & bắp nước CGV',                  FALSE, FALSE, 0.0700, 'SEED26-VAR-019', 'EMAIL'),
        (2026072107, 4, 3, 13, -105000.00, 'EXPENSE', 'MOMO PETROLIMEX DO XANG RON95',                 'Đổ xăng RON95 Petrolimex',                 FALSE, FALSE, 0.0300, 'SEED26-VAR-020', 'EMAIL'),
        (2026072322, 6, 8,  2, -390000.00, 'EXPENSE', 'VIB LAZADA MUA DO GIA DUNG NHA BEP',            'Mua đồ gia dụng trên Lazada',              FALSE, FALSE, 0.1100, 'SEED26-VAR-021', 'PDF'),
        (2026072511, 18,1, NULL,-500000.00,'EXPENSE', 'VCB CK MUNG CUOI DONG NGHIEP',                  'Quà mừng cưới đồng nghiệp',                FALSE, FALSE, 0.1300, 'SEED26-VAR-022', 'EMAIL'),
        (2026072719, 1, 5, 12, -295000.00, 'EXPENSE', 'TCB BACH HOA XANH RAU CU THIT CA',              'Mua thực phẩm tươi Bách Hóa Xanh',         FALSE, FALSE, 0.0500, 'SEED26-VAR-023', 'CSV'),
        (2026073021, 1, 3,  5,  -92000.00, 'EXPENSE', 'MOMO PHUC LONG COFFEE & TEA',                   'Cà phê & bánh tối Phúc Long',              FALSE, FALSE, 0.0500, 'SEED26-VAR-024', 'TELEGRAM'),

        -- Tháng 08/2026 (12 bản ghi)
        (2026080219, 8, 5, NULL,-420000.00,'EXPENSE', 'TCB QR AN TOI CUNG NHOM DO AN',                 'Liên hoan nhóm đồ án cuối tuần',           FALSE, FALSE, 0.1000, 'SEED26-VAR-025', 'EMAIL'),
        (2026080408, 1, 3,  4,  -65000.00, 'EXPENSE', 'MOMO HIGHLANDS COFFEE SANG',                    'Cà phê sáng Highlands Coffee',             FALSE, FALSE, 0.0400, 'SEED26-VAR-026', 'TELEGRAM'),
        (2026080822, 6, 7,  1, -620000.00, 'EXPENSE', 'SHOPEEPAY SALE 8/8 SHOPEE GIAY THE THAO',       'Săn sale 8/8 Shopee giày thể thao',        FALSE, FALSE, 0.1600, 'SEED26-VAR-027', 'CSV'),
        (2026081112, 1, 4,  6, -240000.00, 'EXPENSE', 'WINMART THUC PHAM TRUA T08',                    'Mua đồ ăn siêu thị WinMart',               FALSE, FALSE, 0.0500, 'SEED26-VAR-028', 'TELEGRAM'),
        (2026081307, 4, 3,  3,  -75000.00, 'EXPENSE', 'MOMO GRABCAR DI HOP KHACH HANG',                'Di chuyển GrabCar đi họp',                 FALSE, FALSE, 0.0500, 'SEED26-VAR-029', 'EMAIL'),
        (2026081520, 7, 6,  7, -250000.00, 'EXPENSE', 'ZALOPAY CGV CINEMAS VE XEM PHIM',               'Xem phim tối thứ 7 CGV',                   FALSE, FALSE, 0.0700, 'SEED26-VAR-030', 'EMAIL'),
        (2026081818, 1, 5, 12, -330000.00, 'EXPENSE', 'TCB BACH HOA XANH THUC PHAM TUAN',              'Đi chợ thực phẩm Bách Hóa Xanh',           FALSE, FALSE, 0.0600, 'SEED26-VAR-031', 'CSV'),
        (2026082014, 5, 1, 15, -280000.00, 'EXPENSE', 'VCB PHARMACITY MUA THUOC & KHAN Y TE',          'Mua thuốc tại Pharmacity',                 FALSE, FALSE, 0.0900, 'SEED26-VAR-032', 'TELEGRAM'),
        (2026082210, 9, 8, NULL,-920000.00,'EXPENSE', 'VIB DAT PHONG HOMESTAY TAM DAO CUOI TUAN',      'Du lịch cuối tuần Tam Đảo',                FALSE, FALSE, 0.1800, 'SEED26-VAR-033', 'PDF'),
        (2026082507, 4, 3, 13, -100000.00, 'EXPENSE', 'MOMO PETROLIMEX DO XANG',                       'Đổ xăng Petrolimex',                       FALSE, FALSE, 0.0300, 'SEED26-VAR-034', 'EMAIL'),
        (2026082721, 6, 7, 17, -380000.00, 'EXPENSE', 'SHOPEEPAY TIKTOK SHOP MY PHAM CA NHAN',         'Mua đồ dùng cá nhân TikTok Shop',          FALSE, FALSE, 0.1100, 'SEED26-VAR-035', 'CSV'),
        (2026083019, 1, 3,  5, -110000.00, 'EXPENSE', 'MOMO PHUC LONG TRA & BANH TOI',                 'Trà & bánh tối Phúc Long',                 FALSE, FALSE, 0.0500, 'SEED26-VAR-036', 'TELEGRAM'),

        -- Tháng 09/2026 (13 bản ghi)
        (2026090211, 9, 8, NULL,-850000.00,'EXPENSE', 'VIB VE XE & AN UONG NGHI LE 2/9',               'Đi chơi dịp lễ 2/9',                       FALSE, FALSE, 0.1700, 'SEED26-VAR-037', 'PDF'),
        (2026090408, 1, 3,  4,  -65000.00, 'EXPENSE', 'MOMO HIGHLANDS COFFEE SANG',                    'Cà phê sáng Highlands Coffee',             FALSE, FALSE, 0.0400, 'SEED26-VAR-038', 'TELEGRAM'),
        (2026090922, 6, 7,  1, -580000.00, 'EXPENSE', 'SHOPEEPAY SALE 9/9 SHOPEE DO DUNG HOC TAP',     'Săn sale 9/9 Shopee đồ dùng học tập',      FALSE, FALSE, 0.1500, 'SEED26-VAR-039', 'CSV'),
        (2026091119, 8, 5, NULL,-440000.00,'EXPENSE', 'TCB QR QUAN NUONG BBQ TOI THU 6',               'Ăn BBQ tối thứ 6 cùng bạn bè',             FALSE, FALSE, 0.1000, 'SEED26-VAR-040', 'EMAIL'),
        (2026091318, 1, 5,  6, -360000.00, 'EXPENSE', 'TCB WINMART MUA THUC PHAM TUAN',                'Mua thực phẩm tuần tại WinMart',           FALSE, FALSE, 0.0600, 'SEED26-VAR-041', 'CSV'),
        (2026091607, 4, 3, 14,  -72000.00, 'EXPENSE', 'MOMO XANH SM DI HOC SANG',                      'Di chuyển Xanh SM buổi sáng',              FALSE, FALSE, 0.0400, 'SEED26-VAR-042', 'EMAIL'),
        (2026091812, 1, 4, 11,  -79000.00, 'EXPENSE', 'CIRCLE K AN TRUA NHANH',                        'Ăn trưa nhanh Circle K',                   FALSE, FALSE, 0.0300, 'SEED26-VAR-043', 'TELEGRAM'),
        (2026092020, 7, 6,  7, -230000.00, 'EXPENSE', 'ZALOPAY CGV CINEMAS PHIM CHIEU RAP',            'Xem phim cuối tuần CGV',                   FALSE, FALSE, 0.0700, 'SEED26-VAR-044', 'EMAIL'),
        (2026092215, 16,8, 19, -490000.00, 'EXPENSE', 'VIB UDEMY KHOA HOC APACHE SUPERSET & SQL',      'Mua khóa học Apache Superset & SQL',       FALSE, FALSE, 0.1000, 'SEED26-VAR-045', 'PDF'),
        (2026092407, 4, 3, 13,  -98000.00, 'EXPENSE', 'MOMO PETROLIMEX DO XANG XE MAY',                'Đổ xăng Petrolimex',                       FALSE, FALSE, 0.0300, 'SEED26-VAR-046', 'EMAIL'),
        (2026092621, 6, 7,  2, -410000.00, 'EXPENSE', 'SHOPEEPAY LAZADA MUA BAN PHIM CO MINI',         'Mua phụ kiện máy tính Lazada',             FALSE, FALSE, 0.1200, 'SEED26-VAR-047', 'CSV'),
        (2026092818, 1, 5, 12, -315000.00, 'EXPENSE', 'TCB BACH HOA XANH DO AN TUAN',                  'Mua thực phẩm Bách Hóa Xanh',              FALSE, FALSE, 0.0500, 'SEED26-VAR-048', 'CSV'),
        (2026093020, 1, 3,  5,  -86000.00, 'EXPENSE', 'MOMO PHUC LONG TRA DAO CAM SA',                 'Trà đào tối Phúc Long',                    FALSE, FALSE, 0.0400, 'SEED26-VAR-049', 'TELEGRAM'),

        -- Tháng 10/2026 (13 bản ghi)
        (2026100319, 8, 5, NULL,-490000.00,'EXPENSE', 'TCB QR GAP GO BAN BE TOI THU 7',                'Gặp gỡ ăn tối bạn bè thứ 7',               FALSE, FALSE, 0.1100, 'SEED26-VAR-050', 'EMAIL'),
        (2026100508, 1, 3,  4,  -69000.00, 'EXPENSE', 'MOMO HIGHLANDS COFFEE SANG',                    'Cà phê sáng Highlands Coffee',             FALSE, FALSE, 0.0400, 'SEED26-VAR-051', 'TELEGRAM'),
        (2026100812, 1, 4,  6, -225000.00, 'EXPENSE', 'WINMART MUA TRAI CAY & SUA',                    'Mua trái cây & sữa tại WinMart',           FALSE, FALSE, 0.0500, 'SEED26-VAR-052', 'TELEGRAM'),
        (2026101022, 6, 7,  1, -670000.00, 'EXPENSE', 'SHOPEEPAY SALE 10/10 SHOPEE DO THU DONG',       'Săn sale 10/10 Shopee đồ thu đông',        FALSE, FALSE, 0.1600, 'SEED26-VAR-053', 'CSV'),
        (2026101307, 4, 3, 13, -102000.00, 'EXPENSE', 'MOMO PETROLIMEX DO XANG RON95',                 'Đổ xăng RON95 Petrolimex',                 FALSE, FALSE, 0.0300, 'SEED26-VAR-054', 'EMAIL'),
        (2026101620, 7, 6,  7, -270000.00, 'EXPENSE', 'ZALOPAY CGV CINEMAS VE XEM PHIM',               'Xem phim tối thứ 6 tại CGV',               FALSE, FALSE, 0.0700, 'SEED26-VAR-055', 'EMAIL'),
        (2026101818, 1, 5, 12, -355000.00, 'EXPENSE', 'TCB BACH HOA XANH DI CHO CUOI TUAN',            'Đi chợ cuối tuần Bách Hóa Xanh',           FALSE, FALSE, 0.0600, 'SEED26-VAR-056', 'CSV'),
        (2026102017, 18,1, NULL,-650000.00,'EXPENSE', 'VCB MUA HOA & QUA NGAY 20/10',                  'Quà tặng ngày Phụ nữ Việt Nam 20/10',      FALSE, FALSE, 0.1400, 'SEED26-VAR-057', 'EMAIL'),
        (2026102208, 4, 3,  3,  -58000.00, 'EXPENSE', 'MOMO GRABBIKE DI LAM SANG',                     'Di chuyển GrabBike đi làm',                FALSE, FALSE, 0.0400, 'SEED26-VAR-058', 'EMAIL'),
        (2026102421, 6, 8, 17, -480000.00, 'EXPENSE', 'VIB TIKTOK SHOP MUA TAI NGHE BLUETOOTH',        'Mua tai nghe Bluetooth TikTok Shop',       FALSE, FALSE, 0.1300, 'SEED26-VAR-059', 'PDF'),
        (2026102614, 5, 1, 15, -195000.00, 'EXPENSE', 'VCB PHARMACITY MUA KHANG SINH & VITAMIN',       'Mua thuốc & vitamin Pharmacity',           FALSE, FALSE, 0.0800, 'SEED26-VAR-060', 'TELEGRAM'),
        (2026102819, 1, 5,  6, -320000.00, 'EXPENSE', 'TCB WINMART MUA DO AN TUAN',                    'Mua thực phẩm tuần WinMart',               FALSE, FALSE, 0.0600, 'SEED26-VAR-061', 'CSV'),
        (2026103121, 8, 3, NULL,-510000.00,'EXPENSE', 'MOMO TIEC HALLOWEEN CUNG BAN BE',               'Tiệc tối cuối tháng cùng bạn bè',          FALSE, FALSE, 0.1200, 'SEED26-VAR-062', 'EMAIL'),

        -- Tháng 11/2026 (24 bản ghi — có mật độ dày từ 16/11->30/11 để đối chiếu trực tiếp với ai_spending_forecast & làm nổi bật vượt ngân sách Mua sắm!)
        (2026110208, 1, 3,  4,  -69000.00, 'EXPENSE', 'MOMO HIGHLANDS COFFEE PHIN SUA DA',             'Cà phê sáng Highlands Coffee',             FALSE, FALSE, 0.0400, 'SEED26-VAR-063', 'TELEGRAM'),
        (2026110418, 1, 5,  6, -360000.00, 'EXPENSE', 'TCB WINMART THUC PHAM TUAN 1 T11',              'Mua thực phẩm tuần 1 WinMart',             FALSE, FALSE, 0.0600, 'SEED26-VAR-064', 'CSV'),
        (2026110620, 8, 5, NULL,-540000.00,'EXPENSE', 'TCB QR AN TOI TOI THU 6 CUNG DONG NGHIEP',      'Ăn tối thứ 6 cùng đồng nghiệp',            FALSE, FALSE, 0.1100, 'SEED26-VAR-065', 'EMAIL'),
        (2026110817, 4, 3, 13, -110000.00, 'EXPENSE', 'MOMO PETROLIMEX DO XANG RON95',                 'Đổ xăng RON95 Petrolimex',                 FALSE, FALSE, 0.0300, 'SEED26-VAR-066', 'EMAIL'),
        (2026111122, 6, 7,  1, -890000.00, 'EXPENSE', 'SHOPEEPAY MEGA SALE 11/11 SHOPEE AO KHOAC',     'Săn Mega Sale 11/11 Shopee áo khoác',      FALSE, FALSE, 0.1900, 'SEED26-VAR-067', 'CSV'),
        (2026111123, 6, 8,  2, -620000.00, 'EXPENSE', 'VIB MEGA SALE 11/11 LAZADA PHU KIEN',           'Săn Sale 11/11 Lazada phụ kiện',           FALSE, FALSE, 0.1700, 'SEED26-VAR-068', 'PDF'),
        (2026111319, 7, 6,  7, -280000.00, 'EXPENSE', 'ZALOPAY CGV CINEMAS VE XEM PHIM TOI THU 6',     'Xem phim tối thứ 6 tại CGV',               FALSE, FALSE, 0.0800, 'SEED26-VAR-069', 'EMAIL'),
        (2026111418, 1, 5, 12, -390000.00, 'EXPENSE', 'TCB BACH HOA XANH THUC PHAM CUOI TUAN',         'Đi chợ cuối tuần Bách Hóa Xanh',           FALSE, FALSE, 0.0600, 'SEED26-VAR-070', 'CSV'),
        -- Chuỗi đối chiếu hàng ngày 2026-11-16 -> 2026-11-30 (15 ngày khớp với ai_spending_forecast)
        (2026111612, 1, 3,  4, -245000.00, 'EXPENSE', 'MOMO HIGHLANDS & COM TRUA VAN PHONG',           'Cà phê & cơm trưa ngày 16/11',             FALSE, FALSE, 0.0500, 'SEED26-VAR-071', 'TELEGRAM'),
        (2026111718, 1, 5,  6, -310000.00, 'EXPENSE', 'TCB WINMART MUA DO AN NGAY 17/11',              'Mua thực phẩm WinMart ngày 17/11',         FALSE, FALSE, 0.0600, 'SEED26-VAR-072', 'CSV'),
        (2026111808, 4, 3, 14, -185000.00, 'EXPENSE', 'MOMO XANH SM & AN SANG NGAY 18/11',             'Di chuyển Xanh SM & ăn sáng 18/11',        FALSE, FALSE, 0.0500, 'SEED26-VAR-073', 'EMAIL'),
        (2026111919, 1, 4, 11, -275000.00, 'EXPENSE', 'CIRCLE K & AN TOI NGAY 19/11',                  'Ăn uống & tiện lợi ngày 19/11',            FALSE, FALSE, 0.0500, 'SEED26-VAR-074', 'TELEGRAM'),
        (2026112020, 8, 5, NULL,-480000.00,'EXPENSE', 'TCB QR LIEN HOAN TOI THU 6 NGAY 20/11',         'Liên hoan tối thứ 6 ngày 20/11',           FALSE, FALSE, 0.1100, 'SEED26-VAR-075', 'EMAIL'),
        (2026112119, 6, 7, 17, -560000.00, 'EXPENSE', 'SHOPEEPAY TIKTOK SHOP MUA DO DUNG CUOI TUAN',   'Mua sắm cuối tuần TikTok Shop 21/11',      FALSE, FALSE, 0.1400, 'SEED26-VAR-076', 'CSV'),
        (2026112217, 1, 5, 12, -495000.00, 'EXPENSE', 'TCB BACH HOA XANH & CAFE CHU NHAT 22/11',       'Đi chợ & cà phê Chủ Nhật 22/11',           FALSE, FALSE, 0.0900, 'SEED26-VAR-077', 'CSV'),
        (2026112312, 1, 3,  5, -230000.00, 'EXPENSE', 'MOMO PHUC LONG & COM TRUA NGAY 23/11',          'Ăn trưa & trà sữa ngày 23/11',             FALSE, FALSE, 0.0500, 'SEED26-VAR-078', 'TELEGRAM'),
        (2026112418, 5, 1, 15, -290000.00, 'EXPENSE', 'VCB PHARMACITY MUA THUOC & CHAM SOC SUC KHOE',  'Mua thuốc & chăm sóc sức khỏe 24/11',      FALSE, FALSE, 0.0800, 'SEED26-VAR-079', 'TELEGRAM'),
        (2026112521, 6, 8,  1, -435000.00, 'EXPENSE', 'VIB SHOPEE BLACK FRIDAY EARLY DEAL',            'Mua sắm Black Friday Shopee 25/11',        FALSE, FALSE, 0.1300, 'SEED26-VAR-080', 'PDF'),
        (2026112608, 4, 3, 13, -210000.00, 'EXPENSE', 'MOMO PETROLIMEX & AN SANG 26/11',               'Đổ xăng & ăn uống ngày 26/11',             FALSE, FALSE, 0.0500, 'SEED26-VAR-081', 'EMAIL'),
        (2026112720, 7, 6,  7, -460000.00, 'EXPENSE', 'ZALOPAY CGV & AN TOI THU 6 BLACK FRIDAY',       'Xem phim & ăn tối thứ 6 ngày 27/11',       FALSE, FALSE, 0.1100, 'SEED26-VAR-082', 'EMAIL'),
        (2026112819, 8, 5, NULL,-530000.00,'EXPENSE', 'TCB QR GAP GO BAN BE THU 7 28/11',              'Gặp gỡ bạn bè tối thứ 7 ngày 28/11',       FALSE, FALSE, 0.1200, 'SEED26-VAR-083', 'EMAIL'),
        (2026112918, 1, 5,  6, -470000.00, 'EXPENSE', 'TCB WINMART MUA THUC PHAM CHU NHAT 29/11',      'Đi siêu thị WinMart Chủ Nhật 29/11',       FALSE, FALSE, 0.0800, 'SEED26-VAR-084', 'CSV'),
        (2026113012, 1, 3,  4, -260000.00, 'EXPENSE', 'MOMO HIGHLANDS & AN TRUA CUOI THANG 30/11',     'Cà phê & ăn trưa cuối tháng 30/11',        FALSE, FALSE, 0.0600, 'SEED26-VAR-085', 'TELEGRAM'),
        (2026113021, 16,8, 19, -450000.00, 'EXPENSE', 'VIB COURSERA GIA HAN HOC LIEU BI T11',          'Tài liệu học tập BI tháng 11',             FALSE, FALSE, 0.0900, 'SEED26-VAR-086', 'PDF')
) AS v (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
WHERE NOT EXISTS (
    SELECT 1 FROM fact_transactions ft WHERE ft.reference_code = v.reference_code
);


-- =============================================================================
-- 4. GIAO DỊCH CHUYỂN TIỀN NỘI BỘ (6 BẢN GHI: is_internal_transfer = TRUE)
--    Dùng để kiểm chứng tầng Semantic Views loại trừ đúng chuyển tiền nội bộ.
-- =============================================================================
INSERT INTO fact_transactions (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
SELECT
    v.date_id, v.category_id, v.account_id, v.merchant_id,
    v.amount, v.direction, v.raw_description, v.clean_description,
    v.is_internal_transfer, v.is_anomaly, v.anomaly_score,
    v.reference_code, v.source_type
FROM (
    VALUES
        (2026060609, 15, 2, NULL, -3000000.00, 'TRANSFER', 'MBBANK NAP TIEN VI MOMO CA NHAN T06',        'Chuyển tiền nội bộ MB -> MoMo T06',      TRUE, FALSE, 0.0100, 'SEED26-TRF-001', 'EMAIL'),
        (2026070609, 15, 2, NULL, -3000000.00, 'TRANSFER', 'MBBANK NAP TIEN VI MOMO CA NHAN T07',        'Chuyển tiền nội bộ MB -> MoMo T07',      TRUE, FALSE, 0.0100, 'SEED26-TRF-002', 'EMAIL'),
        (2026080609, 15, 1, NULL, -2500000.00, 'TRANSFER', 'VCB CHUYEN TIEN SANG TECHCOMBANK T08',       'Chuyển tiền nội bộ VCB -> TCB T08',      TRUE, FALSE, 0.0100, 'SEED26-TRF-003', 'CSV'),
        (2026090609, 15, 2, NULL, -3000000.00, 'TRANSFER', 'MBBANK NAP TIEN VI MOMO CA NHAN T09',        'Chuyển tiền nội bộ MB -> MoMo T09',      TRUE, FALSE, 0.0100, 'SEED26-TRF-004', 'EMAIL'),
        (2026100609, 15, 1, NULL, -2500000.00, 'TRANSFER', 'VCB NAP TIEN VI ZALOPAY CA NHAN T10',        'Chuyển tiền nội bộ VCB -> ZaloPay T10',  TRUE, FALSE, 0.0100, 'SEED26-TRF-005', 'CSV'),
        (2026110609, 15, 2, NULL, -3500000.00, 'TRANSFER', 'MBBANK NAP TIEN VI MOMO CA NHAN T11',        'Chuyển tiền nội bộ MB -> MoMo T11',      TRUE, FALSE, 0.0100, 'SEED26-TRF-006', 'EMAIL')
) AS v (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
WHERE NOT EXISTS (
    SELECT 1 FROM fact_transactions ft WHERE ft.reference_code = v.reference_code
);


-- =============================================================================
-- 5. GIAO DỊCH BẤT THƯỜNG TĂNG ĐỘT BIẾN DO AI GẮN CỜ (10 BẢN GHI ANOMALY)
--    Phục vụ kiểm thử Câu hỏi 5, Dashboard 03 (Anomaly Feed, Anomaly Rate)
--    và quy tắc cảnh báo alert_ai_high_severity_anomaly (anomaly_score >= 0.85).
-- =============================================================================
INSERT INTO fact_transactions (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
SELECT
    v.date_id, v.category_id, v.account_id, v.merchant_id,
    v.amount, v.direction, v.raw_description, v.clean_description,
    v.is_internal_transfer, v.is_anomaly, v.anomaly_score,
    v.reference_code, v.source_type
FROM (
    VALUES
        (2026062602, 6,  8,  1, -4850000.00, 'EXPENSE', 'VIB POS 02:14AM SHOPEE FLASH SALE DIEN TU DOT BIEN',       'Chi tiêu đột biến 02h sáng trên Shopee (4.85tr)',         FALSE, TRUE, 0.9420, 'SEED26-ANOM-001', 'EMAIL'),
        (2026071901, 17, 8, 18, -1950000.00, 'EXPENSE', 'VIB INTL CHARGE UNRECOGNIZED ANNUAL SUBSCRIPTION 01:32AM', 'Phí gia hạn dịch vụ quốc tế bất thường lúc 01h sáng',     FALSE, TRUE, 0.9150, 'SEED26-ANOM-002', 'PDF'),
        (2026081423, 8,  1, NULL,-3200000.00,'EXPENSE', 'VCB QR THANH TOAN HOA DON TIEC NHOM DOT BIEN 23H',         'Thanh toán hóa đơn tiệc nhóm tăng đột biến (>3 lần TB)',  FALSE, TRUE, 0.8340, 'SEED26-ANOM-003', 'EMAIL'),
        (2026091715, 5,  1, 15, -3450000.00, 'EXPENSE', 'VCB THANH TOAN VIEN PHI & DON THUOC KHAN CAP',             'Chi phí y tế khẩn cấp đột biến (3.45tr)',                 FALSE, TRUE, 0.8760, 'SEED26-ANOM-004', 'TELEGRAM'),
        (2026101203, 6,  8,  2, -5200000.00, 'EXPENSE', 'VIB POS 03:05AM LAZADA DON HANG THIET BI GIA TRI CAO',     'Giao dịch Lazada giá trị rất cao lúc 03h sáng (5.2tr)',   FALSE, TRUE, 0.9610, 'SEED26-ANOM-005', 'EMAIL'),
        (2026102522, 9,  8, NULL,-4100000.00,'EXPENSE', 'VIB BOOKING VE MAY BAY KHONG KE HOACH 22H',                'Đặt vé máy bay đột xuất vượt ngân sách du lịch',          FALSE, TRUE, 0.8120, 'SEED26-ANOM-006', 'PDF'),
        (2026111202, 6,  8,  1, -5800000.00, 'EXPENSE', 'VIB POS 02:18AM SHOPEE MUA DO CONG NGHE DOT BIEN',         'Giao dịch Shopee đột biến 02h sáng sau 11/11 (5.8tr)',    FALSE, TRUE, 0.9740, 'SEED26-ANOM-007', 'EMAIL'),
        (2026111901, 17, 8, NULL,-1850000.00,'EXPENSE', 'VIB CARD CHARGE DOUBLE BILLING CLOUD SERVICE 01:40AM',     'Nghi vấn trừ trùng phí dịch vụ đám mây lúc 01h sáng',     FALSE, TRUE, 0.9280, 'SEED26-ANOM-008', 'EMAIL'),
        (2026112423, 6,  7, 17, -2750000.00, 'EXPENSE', 'SHOPEEPAY TIKTOK SHOP LIVE SALE GIA TRI CAO 23:45',        'Mua sắm livestream TikTok Shop đột biến lúc 23h45',       FALSE, TRUE, 0.7850, 'SEED26-ANOM-009', 'CSV'),
        (2026112902, 8,  1, NULL,-2950000.00,'EXPENSE', 'VCB CK GIAO DICH DEM KHUYA 02:25AM KHONG XAC DINH',        'Giao dịch chuyển khoản khuya đột biến cần rà soát',       FALSE, TRUE, 0.9510, 'SEED26-ANOM-010', 'EMAIL')
) AS v (
    date_id, category_id, account_id, merchant_id,
    amount, direction, raw_description, clean_description,
    is_internal_transfer, is_anomaly, anomaly_score,
    reference_code, source_type
)
WHERE NOT EXISTS (
    SELECT 1 FROM fact_transactions ft WHERE ft.reference_code = v.reference_code
);


-- =============================================================================
-- 6. CHUỖI THỜI GIAN DỰ BÁO CHI TIÊU TỪ MODULE AI (45 NGÀY: 16/11 -> 30/12/2026)
--    - 15 ngày đối chiếu (2026-11-16 -> 2026-11-30): khớp kỳ chi thực tế để
--      kiểm thử trực quan Thực tế vs Dự báo & tính sai số MAPE (đạt <= 15%).
--    - 30 ngày dự báo tương lai (2026-12-01 -> 2026-12-30): kèm khoảng tin cậy
--      95% [lower_bound, upper_bound] cho Dashboard 03 & Burn-rate EOM.
-- =============================================================================
INSERT INTO ai_spending_forecast (
    forecast_date,
    category_id,
    predicted_amount,
    lower_bound,
    upper_bound,
    model_version,
    run_date
)
SELECT
    v.forecast_date,
    NULL::INT AS category_id,
    v.predicted_amount,
    v.lower_bound,
    v.upper_bound,
    'SARIMAX_Prophet_v1.0' AS model_version,
    '2026-11-30 23:00:00+07'::TIMESTAMPTZ AS run_date
FROM (
    VALUES
        -- Giai đoạn đối chiếu Thực tế vs Dự báo (15 ngày cuối tháng 11/2026)
        ('2026-11-16'::DATE, 260000.00, 195000.00, 325000.00),
        ('2026-11-17'::DATE, 290000.00, 220000.00, 360000.00),
        ('2026-11-18'::DATE, 205000.00, 150000.00, 260000.00),
        ('2026-11-19'::DATE, 295000.00, 225000.00, 365000.00),
        ('2026-11-20'::DATE, 450000.00, 355000.00, 545000.00),
        ('2026-11-21'::DATE, 520000.00, 410000.00, 630000.00),
        ('2026-11-22'::DATE, 480000.00, 380000.00, 580000.00),
        ('2026-11-23'::DATE, 250000.00, 190000.00, 310000.00),
        ('2026-11-24'::DATE, 315000.00, 240000.00, 390000.00),
        ('2026-11-25'::DATE, 410000.00, 320000.00, 500000.00),
        ('2026-11-26'::DATE, 230000.00, 175000.00, 285000.00),
        ('2026-11-27'::DATE, 440000.00, 345000.00, 535000.00),
        ('2026-11-28'::DATE, 510000.00, 405000.00, 615000.00),
        ('2026-11-29'::DATE, 495000.00, 390000.00, 600000.00),
        ('2026-11-30'::DATE, 650000.00, 515000.00, 785000.00),

        -- Giai đoạn dự báo 30 ngày tương lai (Tháng 12/2026 — có yếu tố mùa vụ cuối tuần & cuối năm)
        ('2026-12-01'::DATE, 3850000.00, 3450000.00, 4250000.00),
        ('2026-12-02'::DATE,  275000.00,  210000.00,  340000.00),
        ('2026-12-03'::DATE,  260000.00,  195000.00,  325000.00),
        ('2026-12-04'::DATE,  465000.00,  365000.00,  565000.00),
        ('2026-12-05'::DATE,  560000.00,  445000.00,  675000.00),
        ('2026-12-06'::DATE,  515000.00,  405000.00,  625000.00),
        ('2026-12-07'::DATE,  280000.00,  215000.00,  345000.00),
        ('2026-12-08'::DATE,  295000.00,  225000.00,  365000.00),
        ('2026-12-09'::DATE,  265000.00,  200000.00,  330000.00),
        ('2026-12-10'::DATE,  820000.00,  670000.00,  970000.00),
        ('2026-12-11'::DATE,  540000.00,  425000.00,  655000.00),
        ('2026-12-12'::DATE,  950000.00,  760000.00, 1140000.00),
        ('2026-12-13'::DATE,  530000.00,  420000.00,  640000.00),
        ('2026-12-14'::DATE,  270000.00,  205000.00,  335000.00),
        ('2026-12-15'::DATE,  525000.00,  415000.00,  635000.00),
        ('2026-12-16'::DATE,  285000.00,  215000.00,  355000.00),
        ('2026-12-17'::DATE,  295000.00,  225000.00,  365000.00),
        ('2026-12-18'::DATE,  490000.00,  385000.00,  595000.00),
        ('2026-12-19'::DATE,  585000.00,  465000.00,  705000.00),
        ('2026-12-20'::DATE,  545000.00,  430000.00,  660000.00),
        ('2026-12-21'::DATE,  290000.00,  220000.00,  360000.00),
        ('2026-12-22'::DATE,  310000.00,  235000.00,  385000.00),
        ('2026-12-23'::DATE,  340000.00,  260000.00,  420000.00),
        ('2026-12-24'::DATE,  680000.00,  540000.00,  820000.00),
        ('2026-12-25'::DATE,  720000.00,  575000.00,  865000.00),
        ('2026-12-26'::DATE,  590000.00,  465000.00,  715000.00),
        ('2026-12-27'::DATE,  540000.00,  425000.00,  655000.00),
        ('2026-12-28'::DATE,  310000.00,  235000.00,  385000.00),
        ('2026-12-29'::DATE,  325000.00,  245000.00,  405000.00),
        ('2026-12-30'::DATE,  480000.00,  375000.00,  585000.00)
) AS v (forecast_date, predicted_amount, lower_bound, upper_bound)
WHERE NOT EXISTS (
    SELECT 1
    FROM ai_spending_forecast fc
    WHERE fc.forecast_date = v.forecast_date
      AND fc.category_id IS NULL
      AND fc.model_version = 'SARIMAX_Prophet_v1.0'
);

COMMIT;
