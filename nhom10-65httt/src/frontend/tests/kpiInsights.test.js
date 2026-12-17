import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildAiBenchmarkSummary,
  buildCompetitorBenchmark,
  buildHotelBenchmarkComparison,
  calculateRevenueScenario,
  filterPerformanceRecords,
} from '../src/services/kpiInsights.js';

const hotels = [
  { id: 1, name: 'Hotel A', city: 'Đà Nẵng', stars: 5 },
  { id: 2, name: 'Hotel B', city: 'Đà Nẵng', stars: 5 },
  { id: 3, name: 'Hotel C', city: 'Hà Nội', stars: 4 },
];

const priceRecords = [
  { hotelId: 1, price: 3000000 },
  { hotelId: 1, price: 3200000 },
  { hotelId: 2, price: 2400000 },
];

const performanceRecords = [
  { hotelId: 1, hotel: 'Hotel A', city: 'Đà Nẵng', month: '2026-06-01', roomsAvailable: 1000, roomsSold: 800, roomRevenue: 2400000000 },
  { hotelId: 2, hotel: 'Hotel B', city: 'Đà Nẵng', month: '2026-06-01', roomsAvailable: 1000, roomsSold: 600, roomRevenue: 1200000000 },
  { hotelId: 3, hotel: 'Hotel C', city: 'Hà Nội', month: '2026-01-01', roomsAvailable: 500, roomsSold: 250, roomRevenue: 500000000 },
];

test('calculateRevenueScenario computes RevPAR and baseline deltas', () => {
  const result = calculateRevenueScenario({
    price: 3000000,
    roomsAvailable: 100,
    occupancy: 80,
    nights: 30,
    baselineRevenue: 6000000000,
    baselineRevpar: 2000000,
  });

  assert.equal(result.soldRooms, 2400);
  assert.equal(result.revenue, 7200000000);
  assert.equal(result.revpar, 2400000);
  assert.equal(result.revenueDeltaPercent, 20);
  assert.equal(result.revparDelta, 400000);
});

test('filterPerformanceRecords filters by city, stars, and period', () => {
  const byCity = filterPerformanceRecords(performanceRecords, hotels, { city: 'Đà Nẵng' });
  assert.equal(byCity.length, 2);

  const byStars = filterPerformanceRecords(performanceRecords, hotels, { stars: '4 sao' });
  assert.equal(byStars.length, 1);
  assert.equal(byStars[0].hotelId, 3);

  const byPeriod = filterPerformanceRecords(performanceRecords, hotels, {
    period: '3 tháng qua',
    now: new Date('2026-07-15'),
  });
  assert.equal(byPeriod.length, 2);
});

test('buildCompetitorBenchmark computes MPI, ARI, and RGI accurately', () => {
  const result = buildCompetitorBenchmark([hotels[0], hotels[1]], priceRecords, performanceRecords);

  // CompSet totals: 1400 sold / 2000 available = 70% occ, 3.6B / 1400 = 2,571,429 ADR, 1.8M RevPAR
  assert.equal(result.compset.hotelCount, 2);
  assert.equal(result.compset.occupancy, 70);
  assert.equal(result.compset.revpar, 1800000);

  const hotelA = result.rows.find((row) => row.hotelId === 1);
  assert.equal(hotelA.avgPrice, 3100000);
  assert.ok(hotelA.mpi > 100);
  assert.ok(hotelA.ari > 100);
  assert.ok(hotelA.rgi > 100);
});

test('buildHotelBenchmarkComparison compares hotel against same-city/star peers', () => {
  const comparison = buildHotelBenchmarkComparison(hotels[0], hotels, performanceRecords);
  assert.equal(comparison.peerCount, 1);
  assert.equal(comparison.segmentAvg.occupancy, 60);
  assert.equal(comparison.segmentAvg.revpar, 1200000);
  assert.equal(comparison.rgi, 200);
  assert.equal(comparison.monthly.length, 1);
});

test('buildAiBenchmarkSummary caps payload at 15 hotels to match AI proxy limit', () => {
  const manyHotels = Array.from({ length: 20 }, (_, index) => ({
    id: index + 1,
    name: `Hotel ${index + 1}`,
    city: 'Hà Nội',
    stars: 5,
  }));
  const manyPerf = manyHotels.map((hotel, index) => ({
    hotelId: hotel.id,
    hotel: hotel.name,
    city: hotel.city,
    month: '2026-06-01',
    roomsAvailable: 1000,
    roomsSold: 600,
    roomRevenue: (index + 1) * 100000000,
  }));

  const summary = buildAiBenchmarkSummary(manyHotels, [], manyPerf);
  assert.equal(summary.length, 15);
  assert.equal(summary[0].hotelId, 20);
});
