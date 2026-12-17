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
  assert.equal(rows[0].taxFee, 300000); // thuế 2 đêm cũng phải chia về 1 đêm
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

test('giá gạch ngang ở dòng riêng và tiền bữa sáng không bị tính là giá phòng', () => {
  const { rows } = extractPricesFromText(`Phòng Deluxe Giường Đôi
VND 3.200.000
VND 2.500.000
Bữa sáng VND 250.000 (tùy chọn)
Hủy miễn phí trước 18:00 17/12/2026
Giá gốc VND 3.000.000
Giá hiện tại VND 2.300.000
Không hoàn tiền`);
  assert.deepEqual(rows.map((r) => [r.price, r.cancellation]), [
    [2500000, 'Hủy miễn phí trước 18:00 17/12/2026'],
    [2300000, 'Không hoàn tiền'],
  ]);
});

test('hai lựa chọn giá khác nhau của cùng phòng vẫn được giữ riêng', () => {
  const { rows } = extractPricesFromText(`Phòng Deluxe
VND 2.500.000
Miễn phí hủy
VND 2.300.000
Không hoàn tiền`);
  assert.deepEqual(rows.map((r) => r.price), [2500000, 2300000]);
});

test('tiện nghi có chữ "phòng" không thay tên phòng, tín dụng ăn uống không phải giá', () => {
  const { rows } = extractPricesFromText(`Phòng Deluxe
Chọn giường bạn muốn (tùy tình trạng sẵn có)
Phòng
36 m²
Phòng tắm riêng
VND 2.255.500
VND 2.029.950
Đã bao gồm thuế và phí
Bao gồm 150000.00 VND tín dụng ăn/uống
Hủy miễn phí trước 9 tháng 1, 2027
Suite
VND 4.000.000`);
  assert.deepEqual(rows.map((r) => [r.roomType, r.price]), [['Phòng Deluxe', 2029950], ['Suite', 4000000]]);
});

test('dòng "Chúng tôi còn 6 phòng" không thay tên phòng; tên phòng chuẩn hóa Unicode', () => {
  const { rows } = extractPricesFromText(`${'Suite Junior Có Ban Công'.normalize('NFD')}
 Chúng tôi còn 6 phòng
VND 9.950.000
VND 8.955.000 Giá gốc VND 9.950.000 Giá hiện tại VND 8.955.000`);
  assert.deepEqual(rows.map((r) => [r.roomType, r.price]), [['Suite Junior Có Ban Công', 8955000]]);
});
