begin;

alter table public.hotels
  add column if not exists estimated_fields text[] not null default '{}';

with estimates (id, area, stars, rating, room_types) as (
  values
    (294, 'Phố cổ, Hoàn Kiếm', 5, 4.7, array['Classic Room', 'Opera Wing Room', 'Suite']::text[]),
    (295, 'Tây Hồ', 5, 4.6, array['Deluxe', 'Club Room', 'Suite']::text[]),
    (296, 'Thanh Kim, Sa Pa', 4, 4.8, array['Mountain View Villa', 'Premium Valley View']::text[]),
    (297, 'Trung tâm Sa Pa', 5, 4.7, array['Deluxe', 'Junior Suite', 'Suite']::text[]),
    (298, 'Trung tâm Sa Pa', 5, 4.6, array['Deluxe', 'Executive Suite']::text[]),
    (299, 'Bán đảo Sơn Trà', 5, 4.7, array['Resort Room', 'Suite', 'Villa']::text[]),
    (300, 'Bắc Mỹ An, Ngũ Hành Sơn', 5, 4.5, array['Deluxe', 'Ocean Suite', 'Villa']::text[]),
    (301, 'Bắc Mỹ An, Ngũ Hành Sơn', 5, 4.6, array['Superior', 'Deluxe', 'Suite']::text[]),
    (302, 'Cẩm Châu, Hội An', 5, 4.7, array['Deluxe', 'River View Suite']::text[]),
    (303, 'Vĩnh Ninh, Huế', 5, 4.8, array['Superior', 'Deluxe', 'Suite']::text[]),
    (304, 'Trại Mát, Đà Lạt', 5, 4.5, array['Villa', 'Heritage Room', 'Suite']::text[]),
    (305, 'Vịnh Vĩnh Hy', 5, 4.8, array['Ocean Pool Villa', 'Cliff Pool Villa']::text[]),
    (306, 'Dương Đông, Phú Quốc', 5, 4.7, array['Classic Room', 'La Veranda Villa']::text[]),
    (307, 'Cửa Lấp, Dương Tơ, Phú Quốc', 5, 4.8, array['Deluxe', 'Pool Villa']::text[]),
    (308, 'Bãi Khem, An Thới, Phú Quốc', 5, 4.7, array['Pool Villa', 'Garden Villa', 'Beach Villa']::text[]),
    (309, 'Cồn Khương, Cần Thơ', 4, 4.5, array['Superior', 'Deluxe', 'Suite']::text[]),
    (310, 'Quận 3, TP. Hồ Chí Minh', 5, 4.6, array['Deluxe', 'Club Room', 'Suite']::text[]),
    (311, 'Trần Phú, Nha Trang', 5, 4.6, array['Deluxe Ocean View', 'Suite']::text[]),
    (312, 'Hoàn Kiếm, Hà Nội', 5, 4.8, array['Theme Suite', 'Suite']::text[]),
    (313, 'Ba Đình, Hà Nội', 5, 4.4, array['Deluxe', 'Executive Room', 'Suite']::text[]),
    (314, 'Hoàn Kiếm, Hà Nội', 5, 4.5, array['Deluxe', 'Grand Deluxe', 'Opera Suite']::text[]),
    (315, 'Mễ Trì, Nam Từ Liêm', 5, 4.7, array['Deluxe', 'Executive Room', 'Suite']::text[]),
    (316, 'Liễu Giai, Ba Đình', 5, 4.7, array['Deluxe', 'Club Room', 'Suite']::text[]),
    (317, 'Hoàn Kiếm, Hà Nội', 5, 4.8, array['Deluxe', 'Executive Room', 'Suite']::text[]),
    (318, 'Trung tâm Sa Pa', 5, 4.5, array['Deluxe', 'Suite', 'Mountain View']::text[]),
    (319, 'Mai Châu, Hòa Bình', 5, 4.8, array['Hilltop Pool Villa', 'Valley View Villa']::text[]),
    (320, 'Lũng Hồ, Yên Minh, Hà Giang', 5, 4.8, array['Valley Villa', 'Mountain Villa']::text[]),
    (321, 'Bãi biển Cát Cò, Cát Bà', 5, 4.8, array['Studio', 'Deluxe', 'Villa']::text[]),
    (322, 'Bãi Cháy, Hạ Long', 5, 4.4, array['Deluxe', 'Executive Room', 'Suite']::text[]),
    (323, 'Yên Tử, Uông Bí', 5, 4.7, array['Deluxe', 'Suite', 'Villa']::text[]),
    (324, 'Tam Cốc, Ninh Bình', 4, 4.4, array['Deluxe', 'Villa']::text[]),
    (325, 'Tam Cốc, Ninh Bình', 4, 4.7, array['Garden Deluxe', 'Bungalow']::text[]),
    (326, 'Lăng Cô, Phú Lộc', 5, 5.0, array['Lagoon Pool Villa', 'Beach Villa']::text[]),
    (327, 'Thành phố Huế', 4, 5.0, array['Deluxe', 'Suite']::text[]),
    (328, 'Trung tâm Huế', 5, 4.8, array['Deluxe', 'Executive Suite']::text[]),
    (329, 'Non Nước, Ngũ Hành Sơn', 5, 4.5, array['Deluxe', 'Club Room', 'Suite']::text[]),
    (330, 'Non Nước, Ngũ Hành Sơn', 5, 4.7, array['Pool Villa', 'Babylon Room', 'Suite']::text[]),
    (331, 'Non Nước, Ngũ Hành Sơn', 5, 4.7, array['Deluxe', 'Ocean View', 'Suite']::text[]),
    (332, 'Mỹ Khê, Ngũ Hành Sơn', 5, 4.6, array['Pool Villa', 'Wellness Suite', 'Villa']::text[]),
    (333, 'Hà My, Điện Bàn', 5, 4.7, array['One-Bedroom Villa', 'Pool Villa']::text[]),
    (334, 'Duy Hải, Duy Xuyên', 5, 4.6, array['Deluxe', 'Suite']::text[]),
    (335, 'An Hội, Hội An', 5, 4.7, array['Deluxe', 'River View Suite']::text[]),
    (336, 'Cẩm Thanh, Hội An', 4, 4.9, array['Deluxe', 'Suite']::text[]),
    (337, 'Bãi Dài, Quy Nhơn', 5, 4.7, array['Ocean View Pool Villa', 'Hilltop Pool Villa']::text[]),
    (338, 'Xuân Cảnh, Sông Cầu', 5, 4.7, array['Hill Pool Villa', 'Beach Pool Villa']::text[]),
    (339, 'Vĩnh Hòa, Nha Trang', 5, 4.6, array['Deluxe', 'Ocean View', 'Suite']::text[]),
    (340, 'Vĩnh Hòa, Nha Trang', 5, 4.6, array['Deluxe', 'Ocean View', 'Suite']::text[]),
    (341, 'Bãi Đông, Cam Lâm', 5, 4.7, array['Garden View Room', 'Beachfront Villa']::text[]),
    (342, 'Vịnh Ninh Vân', 5, 4.7, array['Pool Villa', 'Rock Villa']::text[]),
    (343, 'Bãi Dài, Cam Lâm', 5, 4.7, array['Deluxe', 'Pool Villa', 'Suite']::text[])
)
update public.hotels as hotels
set area = estimates.area,
    stars = estimates.stars,
    rating = coalesce(hotels.rating, estimates.rating),
    room_types = estimates.room_types,
    estimated_fields = array['area', 'stars', 'room_types']::text[]
      || case
           when hotels.rating is null or 'rating' = any(hotels.estimated_fields)
             then array['rating']::text[]
           else array[]::text[]
         end
from estimates
where hotels.id = estimates.id;

insert into public.room_price_snapshots
  (hotel_id, room_type, price, currency, stay_date, source_name)
select
  hotels.id,
  hotels.room_types[1],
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
  ) / 50000) * 50000,
  'VND',
  current_date + 30,
  'ƯỚC TÍNH - tham khảo cho 1 đêm; không phải giá niêm yết'
from public.hotels as hotels
where not exists (
  select 1
  from public.room_price_snapshots as snapshots
  where snapshots.hotel_id = hotels.id
);

commit;
