import test from 'node:test';
import assert from 'node:assert/strict';
import { buildCaptureRows } from '../src/services/priceCapture.js';
import { validateRows } from '../src/services/priceImport.js';

const hotels = [
  { id: 1, name: 'Avana Retreat' },
  { id: 2, name: 'Sofitel Legend Metropole Hà Nội' },
];
const context = { hotel: '', channel: 'Booking', stayDate: '2026-12-20', url: '', observedDate: '2026-12-16' };
const extraction = (hotel, row = {}) => ({ hotel, warnings: [], rows: [{ roomType: 'Deluxe', price: 2500000, taxFee: 0, currency: 'VND', ...row }] });

test('khớp gần đúng tên khách sạn thì phải cảnh báo trên từng dòng', () => {
  const { rows } = buildCaptureRows(extraction('Sofitel Metropole'), context, hotels);
  assert.equal(rows[0].hotel, 'Sofitel Legend Metropole Hà Nội');
  assert.match(rows[0].extraWarnings[0], /khớp gần đúng/);
});

test('cảnh báo khi khách sạn đang chọn khác khách sạn trên trang', () => {
  const { rows } = buildCaptureRows(extraction('Avana Retreat'), { ...context, hotel: hotels[1].name }, hotels);
  assert.equal(rows[0].hotel, hotels[1].name);
  assert.match(rows[0].extraWarnings[0], /khác khách sạn đang chọn/);
  const same = buildCaptureRows(extraction('Avana Retreat'), { ...context, hotel: 'avana retreat' }, hotels);
  assert.deepEqual(same.rows[0].extraWarnings, []);
});

test('nhắc khi thiếu ngày nhận phòng hoặc không rõ khách sạn', () => {
  const { warnings } = buildCaptureRows(extraction(''), { ...context, stayDate: '' }, hotels);
  assert.match(warnings.join('\n'), /Chưa xác định được khách sạn/);
  assert.match(warnings.join('\n'), /Chưa chọn ngày nhận phòng/);
});

test('không cho nạp giá ngoại tệ vì hệ thống phân tích theo VND', () => {
  const { rows } = buildCaptureRows(extraction('Avana Retreat', { price: 120, currency: 'USD' }), context, hotels);
  const { results } = validateRows(rows, { hotels, today: new Date(2026, 11, 16) });
  assert.equal(results[0].status, 'invalid');
  assert.match(results[0].errors.join(), /USD/);
});
