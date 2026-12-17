import test from 'node:test';
import assert from 'node:assert/strict';
import { describeCity, parseCommand, resolveCommand } from '../src/services/mapVoice.js';

test('nhận ra điểm đến trong câu nói, có dấu hoặc không dấu', () => {
  const cases = { 'Đà Nẵng': 'Đà Nẵng', 'cho tôi xem khách sạn ở huế': 'Huế', 'Sài Gòn.': 'TP. Hồ Chí Minh', 'thành phố Hồ Chí Minh': 'TP. Hồ Chí Minh', 'sapa': 'Sa Pa', 'bản đồ Nha Trang': 'Nha Trang', 'can tho': 'Cần Thơ' };
  Object.entries(cases).forEach(([text, name]) => assert.deepEqual(parseCommand(text), { type: 'city', name }, text));
});

test('nhận ra các lệnh điều khiển', () => {
  assert.deepEqual(parseCommand('nơi nào đắt nhất'), { type: 'top', metric: 'price', order: 'max' });
  assert.deepEqual(parseCommand('Giá thấp nhất ở đâu?'), { type: 'top', metric: 'price', order: 'min' });
  assert.deepEqual(parseCommand('khách sạn năm sao'), { type: 'stars', value: 5 });
  assert.deepEqual(parseCommand('khách sạn 4 sao'), { type: 'stars', value: 4 });
  assert.equal(parseCommand('trình chiếu').type, 'tour');
  assert.equal(parseCommand('dừng lại').type, 'stop');
  assert.equal(parseCommand('đúng rồi').type, 'unknown');
  assert.equal(parseCommand('xem tất cả').type, 'all');
  assert.deepEqual(parseCommand('ảnh vệ tinh'), { type: 'view', value: 'satellite' });
  assert.equal(parseCommand('').type, 'unknown');
});

test('trả lời theo dữ liệu đang lọc và nói rõ khi phần lớn là ước tính', () => {
  const cities = [
    { name: 'Huế', count: 3, price: 3500000, estimatedPrices: 36, realPrices: 2 },
    { name: 'Vĩnh Hy', count: 1, price: 15300000, estimatedPrices: 0, realPrices: 2 },
  ];
  assert.equal(describeCity(cities[0]), 'Huế có 3 khách sạn, giá trung bình khoảng 3,5 triệu đồng một đêm. Phần lớn là giá ước tính.');
  assert.doesNotMatch(describeCity(cities[1]), /ước tính/);
  assert.equal(resolveCommand(parseCommand('đắt nhất'), cities).name, 'Vĩnh Hy');
  assert.equal(resolveCommand(parseCommand('rẻ nhất'), cities).name, 'Huế');
  assert.equal(resolveCommand(parseCommand('Đà Nẵng'), cities).type, 'none');
});
