import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildPricePositionData,
  detectPriceAnomalies,
} from '../src/services/priceAnomalies.js';

const peerRecords = [
  { id: 1, hotelId: 1, hotel: 'Hotel A', city: 'Hà Nội', stars: 4, roomType: 'Deluxe', price: 1000000, date: '2026-01-01', stayDate: '2026-02-01' },
  { id: 2, hotelId: 2, hotel: 'Hotel B', city: 'Hà Nội', stars: 4, roomType: 'Deluxe', price: 1100000, date: '2026-01-01', stayDate: '2026-02-01' },
  { id: 3, hotelId: 3, hotel: 'Hotel C', city: 'Hà Nội', stars: 4, roomType: 'Deluxe', price: 900000, date: '2026-01-01', stayDate: '2026-02-01' },
  { id: 4, hotelId: 4, hotel: 'Hotel D', city: 'Hà Nội', stars: 4, roomType: 'Deluxe', price: 2000000, date: '2026-01-01', stayDate: '2026-02-01' },
];

test('phát hiện giá cao bất thường so với trung vị của khách sạn cùng phân khúc', () => {
  const anomalies = detectPriceAnomalies(peerRecords);
  assert.equal(anomalies.length, 1);
  assert.equal(anomalies[0].hotel, 'Hotel D');
  assert.equal(anomalies[0].benchmark, 1000000);
  assert.equal(anomalies[0].deviationPercent, 100);
  assert.equal(anomalies[0].direction, 'high');
  assert.equal(anomalies[0].peerCount, 3);
});

test('chỉ giữ snapshot mới nhất và không so sánh khi thiếu số khách sạn đối chứng', () => {
  const records = [
    ...peerRecords.slice(0, 3),
    { ...peerRecords[0], id: 5, price: 3000000, capturedAt: '2026-02-01T10:00:00Z' },
  ];

  assert.deepEqual(detectPriceAnomalies(records), []);
});

test('không gộp ngày lưu trú, loại phòng hoặc hạng sao khác nhau', () => {
  const records = [
    ...peerRecords,
    { ...peerRecords[3], hotelId: 5, hotel: 'Hotel E', price: 2000000, stayDate: '2026-02-02' },
    { ...peerRecords[3], hotelId: 6, hotel: 'Hotel F', price: 2000000, roomType: 'Suite' },
  ];

  assert.deepEqual(detectPriceAnomalies(records), [
    {
      ...peerRecords[3],
      benchmark: 1000000,
      deviationPercent: 100,
      direction: 'high',
      peerCount: 3,
    },
  ]);
});

test('phát hiện cả giá thấp và tôn trọng ngưỡng chênh lệch cấu hình', () => {
  const records = peerRecords.map((record) => ({ ...record, price: record.hotelId === 4 ? 700000 : 1000000 }));
  const anomalies = detectPriceAnomalies(records, { thresholdPercent: 25 });

  assert.equal(anomalies.length, 1);
  assert.equal(anomalies[0].hotel, 'Hotel D');
  assert.equal(anomalies[0].direction, 'low');
  assert.equal(anomalies[0].deviationPercent, -30);
});

test('bản đồ vị thế chỉ thêm khách sạn có KPI công suất và doanh thu tương ứng', () => {
  const performance = peerRecords.map((record) => ({
    hotelId: record.hotelId,
    roomsAvailable: 100,
    roomsSold: record.hotelId === 4 ? 90 : 60,
    roomRevenue: record.hotelId * 1000000,
  }));
  const positions = buildPricePositionData(peerRecords, performance);

  assert.equal(positions.length, 4);
  const highOpportunity = positions.find((item) => item.hotelId === 4);
  assert.equal(highOpportunity.occupancy, 90);
  assert.equal(highOpportunity.revenue, 4000000);
  assert.equal(highOpportunity.deviationPercent, 100);
});
