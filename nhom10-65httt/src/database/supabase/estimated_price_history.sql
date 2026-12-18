begin;

with month_points as (
  select
    date_trunc('month', current_date)
      - make_interval(months => series.month_offset)
      + make_interval(days => least(extract(day from current_date)::integer, 28) - 1)
      + interval '12 hours' as captured_at
  from generate_series(1, 11) as series(month_offset)
),
hotel_bases as (
  select
    hotels.id as hotel_id,
    hotels.room_types[1] as room_type,
    hotels.city,
    hotels.name,
    round((
      case hotels.stars
        when 5 then 4200000::numeric
        when 4 then 2200000::numeric
        else 1300000::numeric
      end
      * case
          when hotels.city in ('Hà Nội', 'TP. Hồ Chí Minh', 'Phú Quốc', 'Nha Trang', 'Cam Ranh') then 1.15
          else 1.0
        end
      * case
          when hotels.name = 'Amanoi' then 3.5
          when hotels.name = 'Six Senses Ninh Van Bay' then 3.0
          when hotels.name = 'P''apiu Resort' then 2.4
          when hotels.name in ('Four Seasons Resort The Nam Hai, Hoi An', 'Zannier Hotels Bãi San Hô') then 2.2
          when hotels.name in ('Capella Hanoi', 'Avana Retreat', 'Banyan Tree Lang Co Vietnam', 'Anantara Quy Nhon Villas') then 1.8
          else 1.0
        end
    ) / 50000) * 50000 as base_price
  from public.hotels as hotels
),
estimated_points as (
  select
    hotel_bases.hotel_id,
    hotel_bases.room_type,
    month_points.captured_at,
    round((
      hotel_bases.base_price
      * case extract(month from month_points.captured_at)::integer
          when 1 then 1.08
          when 2 then 1.15
          when 6 then 1.10
          when 7 then 1.15
          when 8 then 1.10
          when 9 then 0.95
          when 10 then 0.92
          else 1.0
        end
      * (0.95 + extract(month from month_points.captured_at)::numeric * 0.01)
      * (0.96 + ((hotel_bases.hotel_id * 13 + extract(month from month_points.captured_at)::integer * 7) % 9) * 0.01)
    ) / 50000) * 50000 as estimated_price
  from hotel_bases
  cross join month_points
)
insert into public.room_price_snapshots
  (hotel_id, room_type, price, currency, stay_date, captured_at, source_name)
select
  estimated_points.hotel_id,
  estimated_points.room_type,
  estimated_points.estimated_price,
  'VND',
  estimated_points.captured_at::date + 30,
  estimated_points.captured_at,
  'ƯỚC TÍNH - chuỗi tháng minh họa; không phải dữ liệu lịch sử hay giá niêm yết'
from estimated_points
where not exists (
  select 1
  from public.room_price_snapshots as snapshots
  where snapshots.hotel_id = estimated_points.hotel_id
    and snapshots.captured_at = estimated_points.captured_at
    and snapshots.source_name = 'ƯỚC TÍNH - chuỗi tháng minh họa; không phải dữ liệu lịch sử hay giá niêm yết'
);

commit;
