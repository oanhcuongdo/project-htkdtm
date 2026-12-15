import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildDataQualitySummary,
  buildSystemOverview,
  calculatePercentChange,
  getDashboardPeriodRanges,
  isDateInRange,
} from '../src/services/dashboardAnalytics.js';

test('annual dashboard range compares 2026 with the previous calendar year', () => {
  const { current, previous } = getDashboardPeriodRanges('Năm 2026');

  assert.equal(current.start.getFullYear(), 2026);
  assert.equal(current.start.getMonth(), 0);
  assert.equal(current.end.getFullYear(), 2027);
  assert.equal(previous.start.getFullYear(), 2025);
  assert.equal(previous.end.getTime(), current.start.getTime());
});

test('date ranges include the start and exclude the end', () => {
  const range = {
    start: new Date('2026-01-01T00:00:00.000Z'),
    end: new Date('2027-01-01T00:00:00.000Z'),
  };

  assert.equal(isDateInRange('2026-01-01T00:00:00.000Z', range), true);
  assert.equal(isDateInRange('2027-01-01T00:00:00.000Z', range), false);
  assert.equal(isDateInRange('not-a-date', range), false);
});

test('percent change is unavailable when the baseline is zero', () => {
  assert.equal(calculatePercentChange(120, 100), 20);
  assert.equal(calculatePercentChange(80, 100), -20);
  assert.equal(calculatePercentChange(120, 0), null);
});

test('data quality summary reports completeness, duplicates, coverage, and freshness', () => {
  const summary = buildDataQualitySummary([
    { hotelId: 1, roomType: 'Deluxe', price: 2500000, date: '2026-06-01', capturedAt: '2026-06-02T10:00:00Z' },
    { hotelId: 1, roomType: 'deluxe', price: 2600000, date: '2026-06-01', capturedAt: '2026-06-03T10:00:00Z' },
    { hotelId: 2, roomType: '', price: 0, date: '' },
  ], [{ id: 1 }, { id: 2 }, { id: 3 }]);

  assert.equal(summary.totalRecords, 3);
  assert.equal(summary.incompleteCount, 1);
  assert.equal(summary.duplicateCount, 1);
  assert.ok(Math.abs(summary.completePercent - 200 / 3) < 1e-10);
  assert.equal(summary.hotelsWithPrices, 2);
  assert.equal(summary.hotelCount, 3);
  assert.equal(summary.latestUpdatedAt, '2026-06-03T10:00:00.000Z');
});

test('system overview reports actual catalog and record counts with latest snapshot date', () => {
  const summary = buildSystemOverview(
    [{ id: 1 }, { id: 2 }],
    [
      { capturedAt: '2026-07-01T10:00:00Z' },
      { date: '2026-07-03' },
    ],
    [{ id: 1 }, { id: 2 }, { id: 3 }],
  );

  assert.equal(summary.hotelCount, 2);
  assert.equal(summary.priceSnapshotCount, 2);
  assert.equal(summary.performanceRecordCount, 3);
  assert.equal(summary.latestSnapshotAt, '2026-07-03T00:00:00.000Z');
});
