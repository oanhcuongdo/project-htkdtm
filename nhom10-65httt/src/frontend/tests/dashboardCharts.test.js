import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildHotelPerformanceMatrix,
  buildHotelPerformanceRadar,
} from '../src/services/dashboardCharts.js';

const hotels = [
  { hotelId: 1, hotel: 'Hotel A', occupancy: 90, revpar: 900, adr: 1000, revenue: 9000 },
  { hotelId: 2, hotel: 'Hotel B', occupancy: 60, revpar: 700, adr: 1100, revenue: 7000 },
  { hotelId: 3, hotel: 'Hotel C', occupancy: 80, revpar: 500, adr: 625, revenue: 5000 },
  { hotelId: 4, hotel: 'Hotel D', occupancy: 40, revpar: 300, adr: 750, revenue: 3000 },
];

test('ma trận hiệu suất chia khách sạn theo trung vị danh mục', () => {
  const matrix = buildHotelPerformanceMatrix(hotels);

  assert.equal(matrix.medianOccupancy, 70);
  assert.equal(matrix.medianRevpar, 600);
  assert.equal(matrix.hotels.find((hotel) => hotel.hotelId === 1).quadrant, 'leader');
  assert.equal(matrix.hotels.find((hotel) => hotel.hotelId === 3).quadrant, 'optimize-rate');
  assert.equal(matrix.hotels.find((hotel) => hotel.hotelId === 2).quadrant, 'balance-demand');
  assert.equal(matrix.hotels.find((hotel) => hotel.hotelId === 4).quadrant, 'improve');
});

test('radar xếp hạng theo RevPAR và chuẩn hóa mỗi chỉ số độc lập về 100', () => {
  const radar = buildHotelPerformanceRadar(hotels, 2);

  assert.deepEqual(radar.hotels.map((hotel) => hotel.hotelId), [1, 2]);
  assert.deepEqual(radar.data[0], { metric: 'ADR', '1': 91, '2': 100 });
  assert.deepEqual(radar.data[1], { metric: 'Công suất', '1': 100, '2': 67 });
  assert.equal(radar.data[2]['1'], 100);
  assert.equal(radar.data[2]['2'], 78);
});

test('biểu đồ trả về trạng thái trống khi chưa có KPI hợp lệ', () => {
  assert.deepEqual(buildHotelPerformanceMatrix([]), {
    hotels: [],
    medianOccupancy: 0,
    medianRevpar: 0,
    maxRevpar: 0,
  });
  assert.deepEqual(buildHotelPerformanceRadar([{ hotelId: 1, revpar: 10 }]).hotels, []);
});
