import assert from 'node:assert/strict';
import test from 'node:test';
import {
  buildPerformanceHealthSummary,
  buildPerformanceTemplateCsv,
  computeRowKpis,
  normalizeReportMonth,
  parsePerformanceCsvText,
  validatePerformanceRecord,
} from '../src/services/performanceManagement.js';

const HOTELS = [
  { id: 1, name: 'Sofitel Legend Metropole Hanoi', city: 'Hà Nội' },
  { id: 2, name: 'Six Senses Ninh Van Bay', city: 'Nha Trang' },
];

const EXISTING = [
  { id: 10, hotelId: 1, month: '2026-10-01', roomsAvailable: 3000, roomsSold: 2100, roomRevenue: 12_600_000_000, source: 'Nội bộ' },
  { id: 11, hotelId: 1, month: '2026-12-01', roomsAvailable: 3000, roomsSold: 2400, roomRevenue: 14_400_000_000, source: 'Nội bộ' },
];

test('normalizeReportMonth chuẩn hóa nhiều định dạng về YYYY-MM-01', () => {
  assert.equal(normalizeReportMonth('2026-12'), '2026-12-01');
  assert.equal(normalizeReportMonth('2026-12-18'), '2026-12-01');
  assert.equal(normalizeReportMonth('05/2026'), '2026-05-01');
  assert.equal(normalizeReportMonth(new Date(Date.UTC(2026, 6, 15))), '2026-07-01');
  assert.equal(normalizeReportMonth('2026-13'), null);
  assert.equal(normalizeReportMonth(''), null);
});

test('computeRowKpis tính chính xác Occupancy, ADR và RevPAR', () => {
  const kpis = computeRowKpis({ roomsAvailable: 3000, roomsSold: 2100, roomRevenue: 12_600_000_000 });
  assert.equal(kpis.occupancyPct, 70);
  assert.equal(kpis.adr, 6_000_000);
  assert.equal(kpis.revpar, 4_200_000);
  assert.deepEqual(computeRowKpis({ roomsAvailable: 0, roomsSold: 0, roomRevenue: 0 }), { occupancyPct: 0, adr: 0, revpar: 0 });
});

test('validatePerformanceRecord chặn roomsSold > roomsAvailable và trùng kỳ báo cáo', () => {
  const invalid = validatePerformanceRecord(
    { hotelId: 1, reportMonth: '2026-10', roomsAvailable: 100, roomsSold: 120, roomRevenue: -5, source: '' },
    { hotels: HOTELS, existingRecords: EXISTING },
  );
  assert.equal(invalid.valid, false);
  assert.ok(invalid.errors.some((e) => e.includes('vượt quá')));
  assert.ok(invalid.errors.some((e) => e.includes('Đã tồn tại dữ liệu tháng 2026-10')));
  assert.ok(invalid.errors.some((e) => e.includes('Doanh thu')));

  const validEdit = validatePerformanceRecord(
    { hotelId: 1, reportMonth: '2026-10', roomsAvailable: 3000, roomsSold: 2250, roomRevenue: 13_500_000_000, source: 'Nội bộ' },
    { hotels: HOTELS, existingRecords: EXISTING, ignoreId: 10 },
  );
  assert.equal(validEdit.valid, true);
  assert.equal(validEdit.payload.report_month, '2026-10-01');
});

test('buildPerformanceHealthSummary phát hiện đứt quãng chuỗi tháng và tính KPI tổng hợp', () => {
  const summary = buildPerformanceHealthSummary(EXISTING, HOTELS);
  assert.equal(summary.totalRecords, 2);
  assert.equal(summary.coveredHotels, 1);
  assert.equal(summary.monthGaps, 1); // thiếu tháng 2026-11 giữa 2026-10 và 2026-12
  assert.equal(summary.avgOccupancy, 75);
  assert.equal(summary.avgAdr, 6_000_000);
});

test('parsePerformanceCsvText đọc tiêu đề tiếng Việt/Anh, phát hiện lỗi & đánh dấu upsert', () => {
  const csv = [
    'Khách sạn,Tháng báo cáo,Phòng khả dụng,Phòng đã bán,Doanh thu phòng,Nguồn',
    'Sofitel Legend Metropole Hanoi,2026-10,3000,2300,"14.000.000.000",Báo cáo tháng 10',
    'six senses ninh van bay,2026-12,2000,1500,18000000000,Báo cáo nội bộ',
    'Khách sạn không tồn tại,2026-11,100,150,1000000,Test',
  ].join('\n');

  const res = parsePerformanceCsvText(csv, { hotels: HOTELS, existingRecords: EXISTING });
  assert.equal(res.missingHeaders.length, 0);
  assert.equal(res.validRows.length, 2);
  assert.equal(res.validRows[0].isUpdate, true);
  assert.equal(res.validRows[1].isUpdate, false);
  assert.equal(res.invalidRows.length, 1);
  assert.ok(buildPerformanceTemplateCsv().includes('reportMonth,roomsAvailable'));
});
