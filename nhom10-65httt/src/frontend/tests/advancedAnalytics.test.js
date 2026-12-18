import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildExecutiveSummary,
  buildParetoAnalysis,
  buildPerformanceForecast,
  buildPriceDistributionStats,
  buildSeasonalityAnalysis,
} from '../src/services/advancedAnalytics.js';

test('buildPerformanceForecast projects upward linear trend with R^2 = 1', () => {
  const monthly = [
    { month: '2026-01', revenue: 1000000000, occupancy: 60, revpar: 1000000 },
    { month: '2026-02', revenue: 1200000000, occupancy: 65, revpar: 1200000 },
    { month: '2026-03', revenue: 1400000000, occupancy: 70, revpar: 1400000 },
    { month: '2026-04', revenue: 1600000000, occupancy: 75, revpar: 1600000 },
  ];

  const forecast = buildPerformanceForecast(monthly, 3);
  assert.equal(forecast.ready, true);
  assert.equal(forecast.trend, 'up');
  assert.equal(forecast.rSquared, 1);
  assert.equal(forecast.forecastPoints.length, 3);
  assert.equal(forecast.forecastPoints[0].month, '2026-05');
  assert.equal(forecast.forecastPoints[0].forecastRevenue, 1800000000);
  assert.equal(forecast.forecastPoints[2].month, '2026-07');
  assert.equal(forecast.forecastPoints[2].forecastOccupancy, 90);
});

test('buildPerformanceForecast returns not-ready when fewer than 3 months exist', () => {
  const forecast = buildPerformanceForecast([{ month: '2026-01', revenue: 100, occupancy: 50, revpar: 50 }], 3);
  assert.equal(forecast.ready, false);
  assert.equal(forecast.series.length, 0);
});

test('buildSeasonalityAnalysis identifies peak/low months and builds heatmap', () => {
  const records = [
    { hotelId: 1, city: 'Đà Nẵng', month: '2026-01-01', roomsAvailable: 100, roomsSold: 50, roomRevenue: 100000000 },
    { hotelId: 1, city: 'Đà Nẵng', month: '2026-06-01', roomsAvailable: 100, roomsSold: 90, roomRevenue: 300000000 },
    { hotelId: 2, city: 'Hà Nội', month: '2026-01-01', roomsAvailable: 100, roomsSold: 60, roomRevenue: 100000000 },
    { hotelId: 2, city: 'Hà Nội', month: '2026-06-01', roomsAvailable: 100, roomsSold: 80, roomRevenue: 300000000 },
  ];

  const result = buildSeasonalityAnalysis(records);
  assert.equal(result.peakMonth.month, '2026-06');
  assert.equal(result.peakMonth.season, 'Cao điểm');
  assert.equal(result.lowMonth.month, '2026-01');
  assert.equal(result.lowMonth.season, 'Thấp điểm');
  assert.equal(result.heatmap.months.length, 2);
  assert.equal(result.heatmap.rows.length, 2);
});

test('buildParetoAnalysis classifies hotels into ABC revenue groups', () => {
  const hotels = [
    { hotelId: 1, hotel: 'Top 1', city: 'HCM', revenue: 600 },
    { hotelId: 2, hotel: 'Top 2', city: 'HCM', revenue: 250 },
    { hotelId: 3, hotel: 'Mid 1', city: 'HN', revenue: 100 },
    { hotelId: 4, hotel: 'Low 1', city: 'DN', revenue: 50 },
  ];

  const pareto = buildParetoAnalysis(hotels);
  assert.equal(pareto.items[0].abcClass, 'A');
  assert.equal(pareto.items[1].abcClass, 'A');
  assert.equal(pareto.items[2].abcClass, 'B');
  assert.equal(pareto.items[3].abcClass, 'C');
  assert.equal(pareto.summary.groupACount, 2);
  assert.equal(pareto.summary.groupARevenueShare, 85);
});

test('buildPriceDistributionStats computes quartiles, stdDev, and CV%', () => {
  const prices = [
    { stars: 5, city: 'Đà Nẵng', price: 2000000 },
    { stars: 5, city: 'Đà Nẵng', price: 3000000 },
    { stars: 5, city: 'Đà Nẵng', price: 4000000 },
    { stars: 5, city: 'Đà Nẵng', price: 5000000 },
  ];

  const stats = buildPriceDistributionStats(prices, 'stars');
  assert.equal(stats.length, 1);
  assert.equal(stats[0].label, '5 sao');
  assert.equal(stats[0].min, 2000000);
  assert.equal(stats[0].median, 3500000);
  assert.equal(stats[0].max, 5000000);
  assert.ok(stats[0].stdDev > 0);
  assert.ok(stats[0].cvPercent > 0);
});

test('buildExecutiveSummary generates structured BI narrative highlights', () => {
  const summary = buildExecutiveSummary({
    hotels: [{ id: 1, name: 'Hotel A', city: 'Đà Nẵng' }],
    priceRecords: [{ id: 1, hotelId: 1, price: 3000000 }],
    performanceRecords: [
      { hotelId: 1, hotel: 'Hotel A', city: 'Đà Nẵng', month: '2026-01-01', roomsAvailable: 100, roomsSold: 70, roomRevenue: 200000000 },
      { hotelId: 1, hotel: 'Hotel A', city: 'Đà Nẵng', month: '2026-02-01', roomsAvailable: 100, roomsSold: 75, roomRevenue: 220000000 },
      { hotelId: 1, hotel: 'Hotel A', city: 'Đà Nẵng', month: '2026-03-01', roomsAvailable: 100, roomsSold: 80, roomRevenue: 250000000 },
    ],
    anomalies: [{ id: 99 }],
  });

  assert.ok(summary.some((item) => item.id === 'top-city'));
  assert.ok(summary.some((item) => item.id === 'top-hotel'));
  assert.ok(summary.some((item) => item.id === 'forecast'));
  assert.ok(summary.some((item) => item.id === 'anomalies'));
});
