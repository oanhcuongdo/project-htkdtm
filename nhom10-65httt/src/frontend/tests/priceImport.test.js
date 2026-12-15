import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildReportCsv,
  buildTemplateCsv,
  looseKey,
  mapHeaders,
  matchHotel,
  buildHotelIndex,
  parseCsv,
  parseDate,
  parseMoney,
  tableToRows,
  validateRows,
} from '../src/services/priceImport.js';

const hotels = [
  { id: 1, name: 'Sofitel Legend Metropole' },
  { id: 2, name: 'KHÁCH SẠN HOÀNG OANH' },
  { id: 3, name: 'Park Hyatt Saigon' },
];
const today = new Date('2026-12-09T10:00:00+07:00');

test('chuẩn hóa giá tiền nhiều định dạng', () => {
  assert.equal(parseMoney('7.500.000 đ'), 7500000);
  assert.equal(parseMoney('7,500,000'), 7500000);
  assert.equal(parseMoney('7500000 VND'), 7500000);
  assert.equal(parseMoney(7500000), 7500000);
  assert.equal(parseMoney('abc'), null);
  assert.equal(parseMoney(''), null);
});

test('chuẩn hóa ngày về YYYY-MM-DD và phát hiện ngày sai', () => {
  assert.deepEqual(parseDate('2026-12-13'), { value: '2026-12-13', ok: true });
  assert.deepEqual(parseDate('13/12/2026'), { value: '2026-12-13', ok: true });
  assert.deepEqual(parseDate('1-2-2026'), { value: '2026-02-01', ok: true });
  assert.equal(parseDate('31/02/2026').ok, false);
  assert.equal(parseDate('hôm qua').ok, false);
  assert.deepEqual(parseDate(''), { value: null, ok: true });
  assert.equal(parseDate(46369).value, '2026-12-13'); // số serial Excel
});

test('đọc CSV dấu phẩy, chấm phẩy, ngoặc kép, BOM và dòng sep=', () => {
  assert.deepEqual(parseCsv('﻿a,b\n1,"x, y"\n'), [['a', 'b'], ['1', 'x, y']]);
  assert.deepEqual(parseCsv('a;b\r\n1;2'), [['a', 'b'], ['1', '2']]);
  assert.deepEqual(parseCsv('sep=,\na,b\n"say ""hi""",2'), [['a', 'b'], ['say "hi"', '2']]);
});

test('nhận tiêu đề cột tiếng Anh và tiếng Việt, báo cột bắt buộc còn thiếu', () => {
  const { mapping, missing } = mapHeaders(['Khách sạn', 'Loại phòng', 'Giá', 'Ngày lưu trú', 'Kênh']);
  assert.deepEqual(Object.keys(mapping).sort(), ['hotel', 'price', 'roomType', 'source', 'stayDate'].sort());
  assert.deepEqual(missing, []);
  assert.deepEqual(mapHeaders(['hotel', 'note']).missing, ['roomType', 'price']);
});

test('so khớp tên khách sạn: chính xác, khớp mềm và gợi ý tên gần đúng', () => {
  const index = buildHotelIndex(hotels);
  assert.equal(matchHotel('  sofitel legend   metropole ', index).hotel.id, 1);
  assert.equal(looseKey('KHÁCH SẠN HOÀNG OANH'), 'hoang oanh');
  const loose = matchHotel('Hoàng Oanh', index);
  assert.equal(loose.hotel.id, 2);
  assert.equal(loose.how, 'loose');
  const missing = matchHotel('Sofitel Metropole', index);
  assert.equal(missing.hotel, null);
  assert.equal(missing.suggestion.id, 1);
  assert.equal(matchHotel('Khách sạn Không Tồn Tại', index).suggestion, null);
});

test('kiểm tra dòng: hợp lệ, lỗi, trùng trong file và trùng với dữ liệu đã có', () => {
  const table = [
    ['hotel', 'roomType', 'price', 'taxFee', 'stayDate', 'observedDate', 'channel'],
    ['Sofitel Legend Metropole', 'Deluxe', '7.500.000 đ', '0', '20/12/2026', '09/12/2026', 'Booking'],
    ['Sofitel Metropole', 'Suite', '9000000', '', '2026-12-20', '', 'Booking'],
    ['Park Hyatt Saigon', 'Park', 'abc', '', '2026-12-20', '', 'Agoda'],
    ['Sofitel Legend Metropole', 'Deluxe', '7500000', '0', '2026-12-20', '2026-12-09', 'Booking'],
    ['Park Hyatt Saigon', 'Park', '6000000', '', '2026-12-20', '', 'Agoda'],
    ['Hoàng Oanh', 'Standard', '500000', '50000', '2026-12-21', '', ''],
    ['', '', '', '', '', '', ''],
  ];
  const existing = [{ hotelId: 3, roomType: 'Park', stayDate: '2026-12-20', source: 'Agoda', price: 6000000 }];
  const { rows } = tableToRows(table);
  assert.equal(rows.length, 6, 'bỏ qua dòng trống');

  const { results, summary } = validateRows(rows, { hotels, existing, defaultSource: 'Thu thập thủ công', today });
  assert.equal(results[0].status, 'valid');
  assert.equal(results[0].payload.price, 7500000);
  assert.equal(results[0].payload.stay_date, '2026-12-20');
  assert.equal(results[0].payload.captured_at, '2026-12-09T12:00:00+07:00');

  assert.equal(results[1].status, 'invalid');
  assert.match(results[1].errors[0], /Có phải "Sofitel Legend Metropole"/);
  assert.equal(results[2].status, 'invalid');
  assert.match(results[2].errors.join(), /không phải số/);
  assert.equal(results[3].status, 'duplicate', 'trùng dòng 2 trong file');
  assert.equal(results[4].status, 'duplicate', 'trùng bản ghi đã có');

  assert.equal(results[5].status, 'valid');
  assert.equal(results[5].payload.hotel_id, 2);
  assert.equal(results[5].payload.price, 550000, 'cộng thuế/phí');
  assert.equal(results[5].payload.source_name, 'Thu thập thủ công', 'dùng nguồn mặc định');
  assert.ok(results[5].warnings.some((w) => w.includes('Đã khớp')));

  assert.deepEqual(
    { valid: summary.valid, invalid: summary.invalid, duplicate: summary.duplicate },
    { valid: 2, invalid: 2, duplicate: 2 },
  );
});

test('chặn giá vượt trần, ngày ghi nhận tương lai và cảnh báo giá bất thường', () => {
  const existing = [5000000, 5200000, 4800000].map((price, i) => ({ hotelId: 1, roomType: `R${i}`, stayDate: null, source: 'X', price }));
  const rows = [
    { rowNumber: 2, hotel: 'Sofitel Legend Metropole', roomType: 'A', price: 600000000, source: 'Booking' },
    { rowNumber: 3, hotel: 'Sofitel Legend Metropole', roomType: 'B', price: 5000000, observedDate: '2027-01-01', source: 'Booking' },
    { rowNumber: 4, hotel: 'Sofitel Legend Metropole', roomType: 'C', price: 50000000, source: 'Booking' },
  ];
  const { results } = validateRows(rows, { hotels, existing, today });
  assert.match(results[0].errors.join(), /vượt mức tối đa/);
  assert.match(results[1].errors.join(), /tương lai/);
  assert.equal(results[2].status, 'valid');
  assert.match(results[2].warnings.join(), /Giá bất thường/);
});

test('bỏ qua dòng mẫu chưa điền loại phòng và giá', () => {
  const rows = [
    { rowNumber: 2, hotel: 'Park Hyatt Saigon', stayDate: '2026-12-12', source: 'Booking' },
    { rowNumber: 3, hotel: 'Park Hyatt Saigon', roomType: 'Park', price: '6500000', source: 'Booking' },
    { rowNumber: 4, hotel: 'Park Hyatt Saigon', roomType: 'Suite', source: 'Booking' },
  ];
  const { results, summary } = validateRows(rows, { hotels, today });
  assert.equal(summary.skipped, 1);
  assert.equal(results.length, 2);
  assert.equal(results[0].status, 'valid');
  assert.match(results[1].errors.join(), /Thiếu giá/, 'có loại phòng nhưng thiếu giá vẫn là lỗi');
});

test('báo lỗi khi file thiếu cột bắt buộc', () => {
  const { missing } = tableToRows([['hotel', 'giá'], ['A', '1']]);
  assert.deepEqual(missing, ['roomType']);
});

test('xuất báo cáo kiểm tra và file mẫu CSV mở được bằng Excel', () => {
  const { results } = validateRows([{ rowNumber: 2, hotel: 'X', roomType: 'Y', price: 'abc', source: 'S' }], { hotels, today });
  const report = buildReportCsv(results);
  assert.ok(report.startsWith('﻿sep=,\n'));
  assert.match(report, /2,Lỗi,X,Y,abc/);
  const template = parseCsv(buildTemplateCsv('Park Hyatt Saigon'));
  assert.deepEqual(tableToRows(template).missing, []);
  assert.equal(template[1][0], 'Park Hyatt Saigon');
});
