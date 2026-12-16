// Kiểm thử đơn vị cho module kiểm tra chất lượng dữ liệu (chạy: npm test).
// Phụ trách: Bùi Ngọc Tùng Sơn (2351160546) - Nhóm 10 - 65HTTT.

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import {
  cityKey, foldDiacritics, isEstimatedSource, isUnknownRoomType, median, profileData, runQualityChecks, validateIngestRecords,
} from '../modules/data-quality.js';

const NOW = new Date('2026-12-09T07:00:00Z');
const ESTIMATE = 'ƯỚC TÍNH - minh họa vận hành; không phải dữ liệu thực';

function fixture() {
  const hotels = [
    { id: 1, name: 'Sofitel Legend Metropole', city: 'Hà Nội', area: 'Hoàn Kiếm', stars: 5, rating: 4.8, rating_source_url: 'https://example.com/1', room_types: ['Deluxe'], estimated_fields: [] },
    { id: 2, name: 'Furama Resort Danang', city: 'Đà Nẵng', area: 'Ngũ Hành Sơn', stars: 5, rating: 4.6, rating_source_url: 'https://example.com/2', room_types: ['Deluxe'], estimated_fields: ['stars'] },
  ];
  const snapshots = [
    { id: 11, hotel_id: 1, room_type: 'Deluxe', price: 6_000_000, currency: 'VND', stay_date: '2026-12-20', captured_at: '2026-12-01T05:00:00Z', source_name: 'Klook' },
    { id: 12, hotel_id: 1, room_type: 'Deluxe', price: 6_200_000, currency: 'VND', stay_date: '2026-12-21', captured_at: '2026-12-02T05:00:00Z', source_name: 'Klook' },
    { id: 13, hotel_id: 1, room_type: 'Suite', price: 6_400_000, currency: 'VND', stay_date: '2026-12-22', captured_at: '2026-12-03T05:00:00Z', source_name: 'Klook' },
    { id: 21, hotel_id: 2, room_type: 'Deluxe', price: 3_000_000, currency: 'VND', stay_date: '2026-12-20', captured_at: '2026-12-01T05:00:00Z', source_name: ESTIMATE },
  ];
  const performance = [
    { id: 101, hotel_id: 1, report_month: '2026-10-01', rooms_available: 3000, rooms_sold: 2100, room_revenue: 2100 * 6_100_000, source_name: ESTIMATE },
    { id: 102, hotel_id: 1, report_month: '2026-11-01', rooms_available: 3000, rooms_sold: 2200, room_revenue: 2200 * 6_100_000, source_name: ESTIMATE },
    { id: 201, hotel_id: 2, report_month: '2026-11-01', rooms_available: 3000, rooms_sold: 1800, room_revenue: 1800 * 3_000_000, source_name: ESTIMATE },
  ];
  return { hotels, snapshots, performance };
}

const issue = (report, code) => report.issues.find((item) => item.code === code);

describe('hàm tiện ích', () => {
  it('chuẩn hóa tiếng Việt, thành phố và nhãn ước tính', () => {
    assert.equal(foldDiacritics('  Đà   Nẵng '), 'da nang');
    assert.equal(cityKey('TP. Hồ Chí Minh'), cityKey('Hồ Chí Minh'));
    assert.equal(isEstimatedSource('ước tính - tham khảo'), true);
    assert.equal(isEstimatedSource('Klook (giá khởi điểm)'), false);
    assert.equal(isUnknownRoomType('Giá khởi điểm (loại phòng chưa rõ)'), true);
    assert.equal(isUnknownRoomType('Deluxe'), false);
    assert.equal(median([5, 1, 3]), 3);
    assert.equal(median([4, 1, 3, 2]), 2.5);
  });
});

describe('runQualityChecks', () => {
  it('dữ liệu sạch không có lỗi mức error', () => {
    const report = runQualityChecks({ ...fixture(), now: NOW });
    assert.equal(report.summary.errors, 0);
    assert.equal(report.totals.snapshots, 4);
    assert.equal(issue(report, 'P10').count, 1, 'đếm snapshot ước tính');
    assert.equal(issue(report, 'K08').count, 3, 'đếm bản ghi vận hành ước tính');
    assert.equal(issue(report, 'H09').count, 1, 'đếm khách sạn có estimated_fields');
  });

  it('phát hiện tên trùng gần đúng, thành phố viết khác nhau và thiếu thuộc tính', () => {
    const data = fixture();
    data.hotels.push({ id: 3, name: 'Sofitel  Legend Métropole', city: 'Ha Noi', area: null, stars: null, rating: null, room_types: [], estimated_fields: [] });
    const report = runQualityChecks({ ...data, now: NOW });
    assert.equal(issue(report, 'H02').count, 1);
    assert.equal(issue(report, 'H06').count, 1);
    assert.equal(issue(report, 'H04').count, 1);
    assert.match(issue(report, 'H04').samples[0], /area, stars, rating, room_types/);
    assert.equal(issue(report, 'H07').count, 1, 'khách sạn #3 chưa có snapshot');
  });

  it('phát hiện snapshot mồ côi, giá lỗi, trùng lặp, ngoại lệ và ngày bất thường', () => {
    const data = fixture();
    data.snapshots.push(
      { id: 14, hotel_id: 1, room_type: 'deluxe', price: 6_000_000, currency: 'VND', captured_at: '2026-12-01T09:00:00Z', source_name: 'klook' },
      { id: 15, hotel_id: 1, room_type: 'Giá khởi điểm (loại phòng chưa rõ)', price: 60_000_000, currency: 'USD', captured_at: '2026-12-31T00:00:00Z', stay_date: '2026-12-01', source_name: 'Klook' },
      { id: 16, hotel_id: 99, room_type: 'Deluxe', price: 0, currency: 'VND', captured_at: '2026-12-01T00:00:00Z', source_name: 'Klook' },
    );
    const report = runQualityChecks({ ...data, now: NOW });
    assert.equal(issue(report, 'P01').count, 1);
    assert.equal(issue(report, 'P02').count, 1);
    assert.equal(issue(report, 'P03').count, 1, '#11 và #14 trùng sau khi chuẩn hóa chữ hoa/thường');
    assert.equal(issue(report, 'P04').count, 1);
    assert.equal(issue(report, 'P05').count, 1, 'giá 60 triệu lệch > 3 lần trung vị');
    assert.equal(issue(report, 'P06').count, 1);
    assert.equal(issue(report, 'P07').count, 1);
    assert.equal(issue(report, 'P08').count, 1);
    assert.ok(report.summary.errors >= 3);
  });

  it('phát hiện lỗi dữ liệu vận hành và chuỗi tháng đứt quãng', () => {
    const data = fixture();
    data.performance.push(
      { id: 103, hotel_id: 1, report_month: '2027-01-01', rooms_available: 3000, rooms_sold: 2000, room_revenue: 2000 * 6_000_000, source_name: ESTIMATE },
      { id: 104, hotel_id: 1, report_month: '2026-11-01', rooms_available: 3000, rooms_sold: 2950, room_revenue: 2950 * 30_000_000, source_name: ESTIMATE },
      { id: 105, hotel_id: 2, report_month: '2026-12-15', rooms_available: 100, rooms_sold: 150, room_revenue: 1, source_name: ESTIMATE },
      { id: 106, hotel_id: 77, report_month: '2026-12-01', rooms_available: 100, rooms_sold: 50, room_revenue: 1, source_name: ESTIMATE },
    );
    const report = runQualityChecks({ ...data, now: NOW });
    assert.equal(issue(report, 'K01').count, 1);
    assert.equal(issue(report, 'K02').count, 1);
    assert.equal(issue(report, 'K03').count, 1);
    assert.equal(issue(report, 'K04').count, 1, 'khách sạn 1 có 2 bản ghi tháng 11');
    assert.equal(issue(report, 'K05').count, 1);
    assert.match(issue(report, 'K05').samples[0], /2026-12/);
    assert.ok(issue(report, 'K06').count >= 1, 'công suất 98,3% hoặc 150%');
    assert.ok(issue(report, 'K07').count >= 1, 'ADR 30 triệu lệch so với giá snapshot ~6 triệu');
  });
});

describe('profileData', () => {
  it('tính KPI tổng hợp đúng công thức ADR, Occupancy, RevPAR', () => {
    const profile = profileData(fixture());
    const revenue = 2100 * 6_100_000 + 2200 * 6_100_000 + 1800 * 3_000_000;
    assert.equal(profile.hotels.total, 2);
    assert.equal(profile.performance.occupancyPct, Math.round((6100 / 9000) * 10000) / 100);
    assert.equal(profile.performance.adr, Math.round(revenue / 6100));
    assert.equal(profile.performance.revpar, Math.round(revenue / 9000));
    assert.equal(profile.snapshots.estimated, 1);
    assert.equal(profile.snapshots.observed, 3);
    assert.equal(profile.performance.monthFrom, '2026-10');
  });
});

describe('validateIngestRecords', () => {
  it('chấp nhận bản ghi hợp lệ (tên không phân biệt hoa thường) và báo lỗi chi tiết', () => {
    const { hotels, snapshots } = fixture();
    const records = [
      { hotel_name: 'furama resort danang', room_type: 'Suite', price: 5_000_000, source_name: 'Agoda', captured_at: '2026-12-08T00:00:00Z' },
      { hotel_name: 'Sofitel Legend Metropole', room_type: 'Deluxe', price: 6_000_000, source_name: 'Klook', captured_at: '2026-12-01T10:00:00Z' },
      { hotel_name: 'Furama Resort Da Nang', room_type: 'Deluxe', price: 'abc', source_name: 'Agoda', currency: 'vnd' },
      { hotel_name: 'furama resort danang', room_type: 'Suite', price: 5_000_000, source_name: 'Agoda', captured_at: '2026-12-08T03:00:00Z' },
    ];
    const result = validateIngestRecords(records, { hotels, snapshots, now: NOW });
    assert.equal(result.valid.length, 1);
    assert.equal(result.valid[0].hotel_id, 2);
    assert.equal(result.errors.length, 3);
    assert.match(result.errors[0].messages.join(' '), /Trùng với snapshot đã có/);
    assert.match(result.errors[1].messages.join(' '), /gợi ý: "Furama Resort Danang"/);
    assert.match(result.errors[1].messages.join(' '), /price "abc"/);
    assert.match(result.errors[1].messages.join(' '), /currency "vnd"/);
    assert.match(result.errors[2].messages.join(' '), /Trùng với bản ghi #1/);
  });

  it('từ chối dữ liệu không phải mảng', () => {
    assert.equal(validateIngestRecords({}).errors.length, 1);
  });
});
