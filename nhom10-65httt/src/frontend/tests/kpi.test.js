import test from 'node:test';
import assert from 'node:assert/strict';
import { months } from '../src/data.js';
import {
  buildCsvContent,
  calculateAdr,
  calculateOccupancy,
  calculateRevpar,
  calculateRevparFromAdr,
  calculateRevenueGrowth,
  compactMoney,
  filterPriceRecords,
  getDashboardSummary,
  money,
  parseImportedPriceRows,
  rankHotelsByRevpar,
  revenueLabel,
} from '../src/kpiAnalytics.js';
import {
  buildSmartInsights,
  calculateRevenueScenario,
} from '../src/services/kpiInsights.js';

const hotels = Array.from({ length: 20 }, (_, index) => ({
  id: index + 1,
  name: `Hotel ${index + 1}`,
  city: index % 2 ? 'Hà Nội' : 'TP. Hồ Chí Minh',
  stars: (index % 4) + 2,
  rating: 4,
  roomTypes: ['Deluxe', 'Suite'],
  base: 2000000 + index * 100000,
}));

const priceRecords = hotels.flatMap((hotel) => months.map((month, monthIndex) => ({
  hotelId: hotel.id,
  hotel: hotel.name,
  city: hotel.city,
  stars: hotel.stars,
  roomType: monthIndex % 2 ? 'Suite' : 'Deluxe',
  price: hotel.base + monthIndex * 50000,
  month,
  monthIndex,
  date: `2025-${String(monthIndex + 1).padStart(2, '0')}-15`,
})));

const monthlyMetrics = months.map((month, index) => {
  const occupancy = 55 + index * 2;
  const adr = 2500000 + index * 100000;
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
  const occupancy = 60 + index;
  const adr = 3000000 + index * 100000;
  return {
    hotelId: hotel.id,
    hotel: hotel.name,
    occupancy,
    adr,
    revpar: Math.round(adr * occupancy / 100),
  };
});

test('tính toán đúng các chỉ số KPI cốt lõi (ADR, Occupancy, RevPAR, Growth)', () => {
  assert.equal(calculateAdr(300000000, 100), 3000000);
  assert.equal(calculateAdr(300000000, 0), 0);

  assert.equal(calculateOccupancy(75, 100), 75);
  assert.equal(calculateOccupancy(120, 100), 100);
  assert.equal(calculateOccupancy(10, 0), 0);

  assert.equal(calculateRevpar(225000000, 100), 2250000);
  assert.equal(calculateRevpar(225000000, 0), 0);
  assert.equal(calculateRevparFromAdr(3000000, 75), 2250000);

  assert.equal(Math.round(calculateRevenueGrowth(4.0, 5.0)), 25);
  assert.equal(calculateRevenueGrowth(0, 5.0), 0);
});

test('định dạng tiền tệ và nhãn hiển thị KPI đúng chuẩn Việt Nam', () => {
  assert.match(money(2500000), /2[.,]500[.,]000/);
  assert.equal(compactMoney(2500000), '2.5 tr');
  assert.equal(revenueLabel(12.34), '12.3 tỷ');
});

test('tổng hợp Dashboard theo các khoảng thời gian 3 tháng, 6 tháng và 12 tháng', () => {
  const summary12 = getDashboardSummary(monthlyMetrics, priceRecords, hotels, '12 tháng qua');
  const summary6 = getDashboardSummary(monthlyMetrics, priceRecords, hotels, '6 tháng qua');
  const summary3 = getDashboardSummary(monthlyMetrics, priceRecords, hotels, '3 tháng qua');

  assert.equal(summary12.count, 12);
  assert.equal(summary6.count, 6);
  assert.equal(summary3.count, 3);
  assert.equal(summary3.chartData.length, 3);

  assert.ok(summary12.totalRevenue > summary6.totalRevenue);
  assert.ok(summary6.totalRevenue > summary3.totalRevenue);
  assert.equal(summary12.topHotels.length, 10);
  assert.ok(summary12.topHotels[0].price >= summary12.topHotels[9].price);

  const segmentTotal = summary12.segmentData.reduce((sum, item) => sum + item.value, 0);
  assert.equal(segmentTotal, 100);
});

test('bộ lọc giá phòng hoạt động chính xác theo khu vực, hạng sao, khoảng giá và từ khóa', () => {
  const hanoi5Star = filterPriceRecords(priceRecords, {
    city: 'Hà Nội',
    stars: '5 sao',
  });
  assert.ok(hanoi5Star.length > 0);
  assert.ok(hanoi5Star.every((r) => r.city === 'Hà Nội' && r.stars === 5));

  const ranged = filterPriceRecords(priceRecords, {
    room: 'Suite',
    minPrice: '2000000',
    maxPrice: '4000000',
  });
  assert.ok(ranged.length > 0);
  assert.ok(ranged.every((r) => r.roomType === 'Suite' && r.price >= 2000000 && r.price <= 4000000));

  const searched = filterPriceRecords(priceRecords, { search: 'hotel 10' });
  assert.equal(searched.length, 12);
  assert.ok(searched.every((r) => r.hotel.includes('Hotel 10')));

  const empty = filterPriceRecords(priceRecords, { search: 'khong-ton-tai-xyz' });
  assert.equal(empty.length, 0);
});

test('xếp hạng RevPAR sắp xếp giảm dần và giới hạn đúng số lượng', () => {
  const top5 = rankHotelsByRevpar(businessMetrics, 5);
  assert.equal(top5.length, 5);
  for (let i = 1; i < top5.length; i += 1) {
    assert.ok(top5[i - 1].revpar >= top5[i].revpar);
  }
});

test('phân tích dữ liệu nhập CSV/Excel hỗ trợ cột tiếng Anh, tiếng Việt và bắt lỗi hợp lệ', () => {
  const imported = parseImportedPriceRows(
    [
      ['Khách sạn', 'Loại phòng', 'Giá', 'Ngày'],
      ['Hotel 1', 'Suite', '8,500,000 đ', '2025-07-20'],
      ['Khách sạn không tồn tại', 'Deluxe', '2000000', '2025-07-20'],
      ['Hotel 2', 'Deluxe', '-100', '2025-07-20'],
    ],
    hotels,
    months,
    'test.csv',
  );

  assert.equal(imported.length, 1);
  assert.equal(imported[0].hotelId, 1);
  assert.equal(imported[0].price, 8500000);
  assert.equal(imported[0].month, 'T.07');
  assert.equal(imported[0].source, 'test.csv');

  assert.throws(
    () => parseImportedPriceRows([['hotel', 'price'], ['Apricot Hotel', '3000000']], hotels, months),
    /Thiếu cột bắt buộc/,
  );

  assert.throws(
    () => parseImportedPriceRows([['hotel', 'roomType', 'price'], ['Unknown', 'Deluxe', '3000000']], hotels, months),
    /Không có dòng hợp lệ/,
  );
});

test('dữ liệu nhập thiếu ngày mặc định về năm 2026', () => {
  const imported = parseImportedPriceRows(
    [
      ['hotel', 'roomType', 'price'],
      ['Hotel 1', 'Suite', '2500000'],
    ],
    hotels,
    months,
  );

  assert.equal(imported[0].date, '2026-01-15');
});

test('tạo nội dung CSV có UTF-8 BOM và escape dấu ngoặc kép đúng chuẩn', () => {
  const csv = buildCsvContent([{ hotel: 'Hotel "A"', price: 2500000 }]);
  assert.ok(csv.startsWith('\ufeffhotel,price\r\n'));
  assert.ok(csv.includes('"Hotel ""A""","2500000"'));
  assert.equal(buildCsvContent([]), '');
});

test('trí tuệ cơ hội tạo khuyến nghị tăng hoặc giảm giá theo công suất và phân khúc', () => {
  const hotelList = [
    { id: 1, name: 'Hotel A', city: 'TP.HCM', stars: 4, base: 2000000 },
  ];
  const priceList = [
    { hotelId: 1, hotel: 'Hotel A', city: 'TP.HCM', stars: 4, price: 2000000 },
  ];
  const performance = [
    { hotelId: 1, hotel: 'Hotel A', city: 'TP.HCM', roomRevenue: 300000000, roomsSold: 100, roomsAvailable: 120 },
  ];

  const insights = buildSmartInsights(hotelList, priceList, performance);
  assert.equal(insights.length, 1);
  assert.equal(insights[0].hotelId, 1);
  assert.equal(insights[0].occupancy, 83.3);
  assert.equal(insights[0].title, 'Cơ hội tăng giá');
  assert.equal(insights[0].targetPrice, 2100000);
});

test('mô phỏng doanh thu tính đúng phòng bán và doanh thu dự kiến', () => {
  const scenario = calculateRevenueScenario({
    price: 2000000,
    roomsAvailable: 100,
    occupancy: 75,
    nights: 30,
  });
  assert.equal(scenario.soldRooms, 2250);
  assert.equal(scenario.revenue, 4500000000);
});
