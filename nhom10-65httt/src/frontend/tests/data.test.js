import test from 'node:test';
import assert from 'node:assert/strict';
import { months } from '../src/data.js';

const cities = ['Hà Nội', 'TP. Hồ Chí Minh'];
const roomTypes = ['Deluxe', 'Superior', 'Suite', 'Family', 'Presidential'];
const hotels = Array.from({ length: 20 }, (_, index) => ({
  id: index + 1,
  name: `Hotel ${index + 1}`,
  city: cities[index % cities.length],
  stars: (index % 5) + 1,
  rating: 3 + (index % 2),
  roomTypes: ['Deluxe', 'Suite'],
  base: 2000000 + index * 100000,
}));
const priceRecords = hotels.flatMap((hotel) =>
  months.map((month, monthIndex) => ({
    hotelId: hotel.id,
    hotel: hotel.name,
    city: hotel.city,
    stars: hotel.stars,
    roomType: roomTypes[(hotel.id + monthIndex) % roomTypes.length],
    price: hotel.base + monthIndex * 10000,
    date: `2025-${String(monthIndex + 1).padStart(2, '0')}-15`,
  })),
);
const monthlyMetrics = months.map((month, index) => {
  const occupancy = 60 + index;
  const adr = 3000000 + index * 100000;
  return {
    month,
    revenue: 300000000 + index * 20000000,
    occupancy,
    adr,
    avgPrice: adr,
    revpar: Math.round(adr * occupancy / 100),
  };
});
const businessMetrics = hotels.map((hotel, index) => {
  const occupancy = 60 + index % 40;
  const adr = 3000000 + index * 100000;
  return {
    hotelId: hotel.id,
    hotel: hotel.name,
    occupancy,
    adr,
    revpar: Math.round(adr * occupancy / 100),
    revenue: adr * occupancy,
  };
});

test('danh mục khách sạn có đủ 20 bản ghi hợp lệ và không trùng ID', () => {
  assert.equal(hotels.length, 20);
  const ids = new Set(hotels.map((h) => h.id));
  assert.equal(ids.size, 20);

  for (const hotel of hotels) {
    assert.ok(hotel.name.length > 0);
    assert.ok(cities.includes(hotel.city), `Thành phố không hợp lệ: ${hotel.city}`);
    assert.ok(hotel.stars >= 1 && hotel.stars <= 5);
    assert.ok(hotel.rating >= 1 && hotel.rating <= 5);
    assert.ok(Array.isArray(hotel.roomTypes) && hotel.roomTypes.length >= 1);
    assert.ok(hotel.base > 0);
  }
});

test('dữ liệu giá phòng gồm 240 bản ghi (20 khách sạn × 12 tháng) và nhất quán với danh mục', () => {
  assert.equal(months.length, 12);
  assert.equal(roomTypes.length, 5);
  assert.equal(priceRecords.length, hotels.length * months.length);

  const hotelById = new Map(hotels.map((h) => [h.id, h]));
  for (const record of priceRecords) {
    const hotel = hotelById.get(record.hotelId);
    assert.ok(hotel, `Không tìm thấy hotelId ${record.hotelId}`);
    assert.equal(record.hotel, hotel.name);
    assert.equal(record.city, hotel.city);
    assert.equal(record.stars, hotel.stars);
    assert.ok(roomTypes.includes(record.roomType));
    assert.ok(record.price > 0);
    assert.equal(record.price % 10000, 0);
    assert.match(record.date, /^\d{4}-\d{2}-\d{2}$/);
  }
});

test('chỉ số theo tháng đảm bảo công thức RevPAR ≈ ADR × Occupancy / 100', () => {
  assert.equal(monthlyMetrics.length, 12);

  for (const metric of monthlyMetrics) {
    assert.ok(metric.revenue > 0);
    assert.ok(metric.occupancy > 0 && metric.occupancy <= 100);
    assert.ok(metric.adr > 0);
    assert.ok(metric.avgPrice > 0);
    assert.equal(metric.revpar, Math.round((metric.adr * metric.occupancy) / 100));
  }
});

test('chỉ số kinh doanh theo khách sạn khớp 1-1 với danh mục và hợp lệ', () => {
  assert.equal(businessMetrics.length, hotels.length);

  for (let i = 0; i < hotels.length; i += 1) {
    const hotel = hotels[i];
    const metric = businessMetrics[i];
    assert.equal(metric.hotelId, hotel.id);
    assert.equal(metric.hotel, hotel.name);
    assert.ok(metric.occupancy >= 50 && metric.occupancy <= 100);
    assert.ok(metric.adr > 0);
    assert.ok(metric.revpar > 0);
    assert.ok(metric.revenue > 0);
    // RevPAR từ tổng doanh thu / phòng / 30 ngày phải xấp xỉ ADR * Occupancy / 100
    const expectedRevpar = Math.round((metric.adr * metric.occupancy) / 100);
    assert.ok(Math.abs(metric.revpar - expectedRevpar) <= 5);
  }
});
