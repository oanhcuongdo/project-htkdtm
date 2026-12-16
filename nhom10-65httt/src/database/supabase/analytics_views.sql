-- Các View tổng hợp phục vụ báo cáo BI & phân tích hiệu quả kinh doanh khách sạn

-- 1. Tổng hợp giá phòng snapshot theo khách sạn
create or replace view public.v_hotel_price_summary as
select
  h.id as hotel_id,
  h.name as hotel_name,
  h.city,
  h.area,
  h.stars,
  h.rating,
  count(rps.id) as snapshot_count,
  round(avg(rps.price), 2) as avg_price,
  min(rps.price) as min_price,
  max(rps.price) as max_price,
  max(rps.captured_at) as last_captured_at
from public.hotels h
left join public.room_price_snapshots rps on rps.hotel_id = h.id
group by h.id, h.name, h.city, h.area, h.stars, h.rating;

-- 2. Tổng hợp các chỉ số vận hành ADR, Occupancy Rate và RevPAR theo khách sạn & tháng
create or replace view public.v_hotel_kpi_monthly as
select
  hmp.id,
  hmp.hotel_id,
  h.name as hotel_name,
  h.city,
  h.stars,
  hmp.report_month,
  hmp.rooms_available,
  hmp.rooms_sold,
  hmp.room_revenue,
  round((hmp.rooms_sold::numeric / nullif(hmp.rooms_available, 0)) * 100, 2) as occupancy_rate,
  round(hmp.room_revenue / nullif(hmp.rooms_sold, 0), 2) as adr,
  round(hmp.room_revenue / nullif(hmp.rooms_available, 0), 2) as revpar,
  hmp.source_name
from public.hotel_monthly_performance hmp
join public.hotels h on h.id = hmp.hotel_id;

-- 3. Thống kê tổng hợp theo thành phố & hạng sao
create or replace view public.v_city_segment_summary as
select
  h.city,
  coalesce(h.stars, 0) as stars,
  count(distinct h.id) as total_hotels,
  round(avg(rps.price), 2) as avg_snapshot_price,
  coalesce(sum(hmp.room_revenue), 0) as total_revenue
from public.hotels h
left join public.room_price_snapshots rps on rps.hotel_id = h.id
left join public.hotel_monthly_performance hmp on hmp.hotel_id = h.id
group by h.city, coalesce(h.stars, 0);

grant select on public.v_hotel_price_summary, public.v_hotel_kpi_monthly, public.v_city_segment_summary to anon, authenticated;