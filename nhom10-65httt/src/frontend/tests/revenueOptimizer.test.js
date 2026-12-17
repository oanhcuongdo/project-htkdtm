import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildElasticityCurve,
  buildHotelHealthScores,
  buildStressTestScenarios,
} from '../src/services/revenueOptimizer.js';

test('buildElasticityCurve identifies higher optimal price under inelastic demand (-0.7)', () => {
  const curve = buildElasticityCurve({
    baseAdr: 3000000,
    baseOccupancy: 75,
    roomsAvailable: 100,
    elasticity: -0.7,
    nights: 30,
  });

  assert.equal(curve.ready, true);
  assert.equal(curve.points.length, 31);
  assert.ok(curve.optimal.price > curve.baseline.price);
  assert.ok(curve.optimal.revpar > curve.baseline.revpar);
  assert.ok(curve.revparUpliftPercent > 0);
  assert.ok(curve.monthlyRevenueGain > 0);
});

test('buildElasticityCurve suggests lowering price when demand is highly elastic (-2.2)', () => {
  const curve = buildElasticityCurve({
    baseAdr: 3000000,
    baseOccupancy: 55,
    roomsAvailable: 100,
    elasticity: -2.2,
    nights: 30,
  });

  assert.equal(curve.ready, true);
  assert.ok(curve.optimal.price < curve.baseline.price);
  assert.ok(curve.optimal.revpar >= curve.baseline.revpar);
});

test('buildStressTestScenarios returns 4 distinct scenarios ordered by strategy', () => {
  const scenarios = buildStressTestScenarios({
    baseAdr: 3000000,
    baseOccupancy: 70,
    roomsAvailable: 80,
    elasticity: -1.0,
    nights: 30,
  });

  assert.equal(scenarios.length, 4);
  const pessimistic = scenarios.find((s) => s.id === 'pessimistic');
  const baseline = scenarios.find((s) => s.id === 'baseline');
  const optimistic = scenarios.find((s) => s.id === 'optimistic');

  assert.ok(pessimistic.revenue30d < baseline.revenue30d);
  assert.ok(optimistic.revenue30d > baseline.revenue30d);
  assert.equal(baseline.deltaPercent, 0);
});

test('buildHotelHealthScores ranks hotels 0-100 with S/A/B/C grades', () => {
  const hotels = [
    { id: 1, name: 'Top Resort', city: 'Đà Nẵng', stars: 5 },
    { id: 2, name: 'Weak Hotel', city: 'Hà Nội', stars: 3 },
  ];
  const priceRecords = [
    { hotelId: 1, price: 4000000 },
    { hotelId: 2, price: 1500000 },
  ];
  const performanceRecords = [
    { hotelId: 1, hotel: 'Top Resort', city: 'Đà Nẵng', month: '2026-01-01', roomsAvailable: 1000, roomsSold: 800, roomRevenue: 3200000000 },
    { hotelId: 1, hotel: 'Top Resort', city: 'Đà Nẵng', month: '2026-02-01', roomsAvailable: 1000, roomsSold: 850, roomRevenue: 3600000000 },
    { hotelId: 2, hotel: 'Weak Hotel', city: 'Hà Nội', month: '2026-01-01', roomsAvailable: 1000, roomsSold: 400, roomRevenue: 600000000 },
    { hotelId: 2, hotel: 'Weak Hotel', city: 'Hà Nội', month: '2026-02-01', roomsAvailable: 1000, roomsSold: 300, roomRevenue: 450000000 },
  ];
  const anomalies = [{ hotelId: 2, deviationPercent: 45 }];

  const scores = buildHotelHealthScores({ hotels, priceRecords, performanceRecords, anomalies });
  assert.equal(scores.length, 2);
  assert.equal(scores[0].hotelId, 1);
  assert.equal(scores[0].grade, 'S');
  assert.ok(scores[0].totalScore >= 80);
  assert.equal(scores[1].hotelId, 2);
  assert.ok(scores[1].totalScore < 50);
  assert.equal(scores[1].grade, 'C');
});
