-- ============================================================================
-- HỆ THỐNG VIEW CHẨN ĐOÁN & KIỂM ĐỊNH CHẤT LƯỢNG DỮ LIỆU TRÊN SUPABASE
-- Dự án: Hệ thống kinh doanh thông minh phân tích giá phòng & hiệu quả kinh doanh khách sạn
-- Nhóm 10 - Lớp 65HTTT | Phụ trách CSDL & Quản lý dữ liệu: Bùi Ngọc Tùng Sơn (2351160546)
-- Tệp: src/database/supabase/data_quality_checks.sql
-- Mô tả: Cung cấp các View quản trị dữ liệu trực tiếp trong PostgreSQL/Supabase,
--        đồng bộ quy tắc kiểm định với công cụ CLI `src/backend/db-tools.js`.
-- ============================================================================

begin;

-- ----------------------------------------------------------------------------
-- 1. VIEW TỔNG QUAN SỨC KHỎE & TỶ LỆ DỮ LIỆU THỰC / ƯỚC TÍNH (v_data_inventory_overview)
-- Giúp nhà quản lý và nhóm phát triển tách bạch rõ dữ liệu quan sát thực tế và
-- dữ liệu ước tính theo đúng yêu cầu Mục 3.3 của Đề cương đồ án.
-- ----------------------------------------------------------------------------
create or replace view public.v_data_inventory_overview as
select
  'hotels'::text as table_name,
  count(*)::bigint as total_rows,
  count(*) filter (where coalesce(cardinality(estimated_fields), 0) = 0)::bigint as observed_rows,
  count(*) filter (where coalesce(cardinality(estimated_fields), 0) > 0)::bigint as estimated_rows,
  round(
    count(*) filter (where coalesce(cardinality(estimated_fields), 0) > 0)::numeric * 100.0
    / nullif(count(*), 0),
    2
  ) as estimated_pct,
  min(created_at) as earliest_record_at,
  max(created_at) as latest_record_at
from public.hotels

union all

select
  'room_price_snapshots'::text as table_name,
  count(*)::bigint as total_rows,
  count(*) filter (where upper(source_name) not like '%ƯỚC TÍNH%')::bigint as observed_rows,
  count(*) filter (where upper(source_name) like '%ƯỚC TÍNH%')::bigint as estimated_rows,
  round(
    count(*) filter (where upper(source_name) like '%ƯỚC TÍNH%')::numeric * 100.0
    / nullif(count(*), 0),
    2
  ) as estimated_pct,
  min(captured_at) as earliest_record_at,
  max(captured_at) as latest_record_at
from public.room_price_snapshots

union all

select
  'hotel_monthly_performance'::text as table_name,
  count(*)::bigint as total_rows,
  count(*) filter (where upper(source_name) not like '%ƯỚC TÍNH%')::bigint as observed_rows,
  count(*) filter (where upper(source_name) like '%ƯỚC TÍNH%')::bigint as estimated_rows,
  round(
    count(*) filter (where upper(source_name) like '%ƯỚC TÍNH%')::numeric * 100.0
    / nullif(count(*), 0),
    2
  ) as estimated_pct,
  min(report_month::timestamptz) as earliest_record_at,
  max(report_month::timestamptz) as latest_record_at
from public.hotel_monthly_performance;

-- ----------------------------------------------------------------------------
-- 2. VIEW KIỂM ĐỊNH CHẤT LƯỢNG DỮ LIỆU ĐA QUY TẮC (v_data_quality_audit)
-- Tổng hợp số lượng bản ghi vi phạm theo từng mã quy tắc (error / warning / info).
-- ----------------------------------------------------------------------------
create or replace view public.v_data_quality_audit as
with hotel_medians as (
  select
    hotel_id,
    count(*) as cnt,
    percentile_cont(0.5) within group (order by price) as median_price
  from public.room_price_snapshots
  where price > 0
  group by hotel_id
),
dup_snapshots as (
  select
    hotel_id,
    lower(btrim(room_type)) as norm_room,
    (captured_at at time zone 'UTC')::date as captured_day,
    lower(btrim(source_name)) as norm_source,
    count(*) as dup_count
  from public.room_price_snapshots
  group by 1, 2, 3, 4
  having count(*) > 1
)
select 'H01'::text as rule_code, 'error'::text as severity, 'hotels'::text as table_name,
       'Tên hoặc thành phố khách sạn bị trống'::text as rule_title,
       count(*)::bigint as violation_count
from public.hotels
where btrim(coalesce(name, '')) = '' or btrim(coalesce(city, '')) = ''

union all

select 'H04', 'warning', 'hotels',
       'Thiếu thuộc tính phân tích (area, stars, rating hoặc room_types)',
       count(*)::bigint
from public.hotels
where btrim(coalesce(area, '')) = ''
   or stars is null
   or rating is null
   or coalesce(cardinality(room_types), 0) = 0

union all

select 'H05', 'warning', 'hotels',
       'Có điểm đánh giá nhưng thiếu đường dẫn nguồn (rating_source_url)',
       count(*)::bigint
from public.hotels
where rating is not null and btrim(coalesce(rating_source_url, '')) = ''

union all

select 'H07', 'warning', 'hotels',
       'Khách sạn chưa có snapshot giá phòng nào',
       count(*)::bigint
from public.hotels h
where not exists (select 1 from public.room_price_snapshots s where s.hotel_id = h.id)

union all

select 'H08', 'warning', 'hotels',
       'Khách sạn chưa có dữ liệu hiệu quả kinh doanh theo tháng',
       count(*)::bigint
from public.hotels h
where not exists (select 1 from public.hotel_monthly_performance p where p.hotel_id = h.id)

union all

select 'P02', 'error', 'room_price_snapshots',
       'Giá phòng không hợp lệ (<= 0 hoặc > 500.000.000 VNĐ)',
       count(*)::bigint
from public.room_price_snapshots
where price <= 0 or price > 500000000

union all

select 'P03', 'error', 'room_price_snapshots',
       'Nhóm snapshot trùng lặp (cùng khách sạn, loại phòng, ngày ghi nhận, nguồn)',
       count(*)::bigint
from dup_snapshots

union all

select 'P04', 'warning', 'room_price_snapshots',
       'Loại phòng chưa xác định rõ (trống hoặc chứa "chưa rõ")',
       count(*)::bigint
from public.room_price_snapshots
where btrim(coalesce(room_type, '')) = ''
   or lower(room_type) like '%chưa rõ%'
   or lower(room_type) like '%không rõ%'

union all

select 'P05', 'warning', 'room_price_snapshots',
       'Giá ngoại lệ (lệch > 3 lần trung vị giá của chính khách sạn)',
       count(*)::bigint
from public.room_price_snapshots s
join hotel_medians m on m.hotel_id = s.hotel_id and m.cnt >= 3
where s.price > m.median_price * 3 or s.price < m.median_price / 3.0

union all

select 'P07', 'warning', 'room_price_snapshots',
       'Ngày lưu trú (stay_date) sớm hơn ngày ghi nhận giá',
       count(*)::bigint
from public.room_price_snapshots
where stay_date is not null and stay_date < (captured_at at time zone 'UTC')::date

union all

select 'K02', 'error', 'hotel_monthly_performance',
       'Số liệu phòng/doanh thu không hợp lệ (rooms_sold > rooms_available hoặc âm)',
       count(*)::bigint
from public.hotel_monthly_performance
where rooms_available <= 0
   or rooms_sold < 0
   or rooms_sold > rooms_available
   or room_revenue < 0

union all

select 'K06', 'warning', 'hotel_monthly_performance',
       'Công suất phòng bất thường (< 20% hoặc > 98%)',
       count(*)::bigint
from public.hotel_monthly_performance
where rooms_available > 0
  and ((rooms_sold::numeric * 100.0 / rooms_available) < 20
    or (rooms_sold::numeric * 100.0 / rooms_available) > 98);

grant select on public.v_data_inventory_overview, public.v_data_quality_audit to anon, authenticated;

commit;

-- ============================================================================
-- TRUY VẤN KIỂM ĐỊNH NHANH TRONG SUPABASE SQL EDITOR:
--   1) Xem tỷ lệ dữ liệu thực vs dữ liệu ước tính:
--      select * from public.v_data_inventory_overview;
--   2) Xem báo cáo kiểm tra chất lượng dữ liệu:
--      select * from public.v_data_quality_audit order by severity, rule_code;
-- ============================================================================
