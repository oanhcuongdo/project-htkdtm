import test from 'node:test';
import assert from 'node:assert/strict';
import { extractPricesFromText } from '../src/services/priceTextExtraction.js';

test('trích giá từ văn bản trang tiếng Việt: thuế/phí, điều kiện hủy, nhiều lựa chọn giá', () => {
  const text = `
Phòng Deluxe Giường Đôi
1 giường đôi lớn
32 m²
VND 3.200.000 VND 2.500.000
+VND 300.000 thuế và phí
Miễn phí hủy trước 18 tháng 12 2026
VND 2.300.000
+VND 276.000 thuế và phí
Không hoàn tiền
Suite Gia Đình
2 giường đơn, 1 giường sofa
VND 4.800.000
Đã bao gồm thuế và phí
`;
  const { rows, warnings } = extractPricesFromText(text);
  assert.deepEqual(warnings, []);
  assert.equal(rows.length, 3);
  assert.deepEqual(rows[0], { roomType: 'Phòng Deluxe Giường Đôi', price: 2500000, taxFee: 300000, currency: 'VND', nights: 1, cancellation: 'Miễn phí hủy trước 18 tháng 12 2026' });
  assert.equal(rows[1].price, 2300000);
  assert.equal(rows[1].cancellation, 'Không hoàn tiền');
  assert.equal(rows[2].roomType, 'Suite Gia Đình');
  assert.equal(rows[2].taxFee, 0);
});

test('trích giá từ văn bản tiếng Anh và quy giá nhiều đêm về giá/đêm', () => {
  const text = `2 nights, 2 adults
Superior Twin Room
2 single beds
VND 5,000,000
+VND 600,000 taxes and fees
Free cancellation before December 18, 2026`;
  const { rows } = extractPricesFromText(text);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].price, 2500000);
  assert.equal(rows[0].nights, 2);
  assert.equal(rows[0].taxFee, 600000);
  assert.match(rows[0].cancellation, /Free cancellation/);
});

test('nhận tên phòng có chữ View/Hướng và bỏ dòng mô tả', () => {
  const { rows } = extractPricesFromText(`Deluxe Ocean View
Hướng biển · 40 m²
VND 3.100.000`);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].roomType, 'Deluxe Ocean View');
});

test('nhận tên phòng tiếng Việt kết thúc bằng chữ có dấu (Biệt thự)', () => {
  const { rows } = extractPricesFromText(`Phòng Deluxe
VND 2.000.000
Biệt thự Hồ Bơi Riêng
VND 14.500.000`);
  assert.deepEqual(rows.map((r) => [r.roomType, r.price]), [['Phòng Deluxe', 2000000], ['Biệt thự Hồ Bơi Riêng', 14500000]]);
});

test('bỏ qua giá không gắn với tên phòng và báo khi không tìm thấy gì', () => {
  assert.equal(extractPricesFromText('Ưu đãi hôm nay VND 1.000.000').rows.length, 0);
  assert.match(extractPricesFromText('').warnings[0], /Không tìm thấy/);
});
