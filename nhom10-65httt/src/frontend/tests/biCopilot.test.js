import test from 'node:test';
import assert from 'node:assert/strict';
import { answerBiQuestionLocally, buildCopilotContext } from '../src/services/biCopilot.js';

const hotels = [
  { id: 1, name: 'InterContinental Danang', city: 'Đà Nẵng', stars: 5, base: 5200000 },
  { id: 2, name: 'Pullman Danang', city: 'Đà Nẵng', stars: 5, base: 3600000 },
  { id: 3, name: 'Metropole Hanoi', city: 'Hà Nội', stars: 5, base: 4800000 },
  { id: 4, name: 'Melia Danang', city: 'Đà Nẵng', stars: 5, base: 3400000 },
  { id: 5, name: 'Furama Resort', city: 'Đà Nẵng', stars: 5, base: 3500000 },
];

const priceRecords = [
  { id: 1, hotelId: 1, hotel: 'InterContinental Danang', city: 'Đà Nẵng', stars: 5, roomType: 'Deluxe', price: 9500000, stayDate: '2026-07-01', capturedAt: '2026-06-01' },
  { id: 2, hotelId: 2, hotel: 'Pullman Danang', city: 'Đà Nẵng', stars: 5, roomType: 'Deluxe', price: 3600000, stayDate: '2026-07-01', capturedAt: '2026-06-01' },
  { id: 3, hotelId: 4, hotel: 'Melia Danang', city: 'Đà Nẵng', stars: 5, roomType: 'Deluxe', price: 3400000, stayDate: '2026-07-01', capturedAt: '2026-06-01' },
  { id: 4, hotelId: 5, hotel: 'Furama Resort', city: 'Đà Nẵng', stars: 5, roomType: 'Deluxe', price: 3500000, stayDate: '2026-07-01', capturedAt: '2026-06-01' },
];

const performanceRecords = [
  { hotelId: 1, hotel: 'InterContinental Danang', city: 'Đà Nẵng', month: '2026-01-01', roomsAvailable: 1000, roomsSold: 800, roomRevenue: 4000000000 },
  { hotelId: 1, hotel: 'InterContinental Danang', city: 'Đà Nẵng', month: '2026-02-01', roomsAvailable: 1000, roomsSold: 820, roomRevenue: 4300000000 },
  { hotelId: 1, hotel: 'InterContinental Danang', city: 'Đà Nẵng', month: '2026-03-01', roomsAvailable: 1000, roomsSold: 850, roomRevenue: 4600000000 },
  { hotelId: 2, hotel: 'Pullman Danang', city: 'Đà Nẵng', month: '2026-03-01', roomsAvailable: 1000, roomsSold: 420, roomRevenue: 1400000000 },
  { hotelId: 3, hotel: 'Metropole Hanoi', city: 'Hà Nội', month: '2026-03-01', roomsAvailable: 800, roomsSold: 640, roomRevenue: 3100000000 },
];

test('buildCopilotContext aggregates full portfolio without 15-hotel truncation', () => {
  const ctx = buildCopilotContext({ hotels, priceRecords, performanceRecords });
  assert.equal(ctx.totals.hotelCount, 5);
  assert.equal(ctx.totals.priceCount, 4);
  assert.equal(ctx.totals.performanceCount, 5);
  assert.equal(ctx.cityRanking.length, 2);
  assert.equal(ctx.forecast.ready, true);
  assert.equal(ctx.anomalies.length, 1);
});

test('answerBiQuestionLocally answers anomaly, forecast, Pareto, and specific hotel queries with tables', () => {
  const ctx = buildCopilotContext({ hotels, priceRecords, performanceRecords });

  const anomalyReply = answerBiQuestionLocally('Snapshot nào bất thường?', ctx, 'admin');
  assert.equal(anomalyReply.source, 'local');
  assert.ok(anomalyReply.table.rows.length > 0);
  assert.ok(anomalyReply.text.includes('InterContinental Danang'));

  const forecastReply = answerBiQuestionLocally('Dự báo doanh thu 3 tháng tới', ctx, 'user');
  assert.ok(forecastReply.table.rows.length === 3);
  assert.ok(forecastReply.highlights.length >= 3);

  const paretoReply = answerBiQuestionLocally('Phân tích Pareto 80/20 theo khu vực', ctx, 'user');
  assert.ok(paretoReply.table.rows.length === 2);
  assert.ok(paretoReply.text.includes('Đà Nẵng'));

  const hotelReply = answerBiQuestionLocally('Phân tích Metropole Hanoi', ctx, 'user');
  assert.ok(hotelReply.text.includes('Metropole Hanoi'));
  assert.equal(hotelReply.highlights.length, 4);
});
