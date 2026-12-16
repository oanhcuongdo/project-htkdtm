import test from 'node:test';
import assert from 'node:assert/strict';
import { cancellationClass, parseCsv, roomSimilarity, scoreSample, summarize } from './evaluate_extraction.mjs';

const truth = [
  { roomType: 'Phòng Deluxe Hướng Thung Lũng', price: 8400000, taxFee: 1302000, cancellation: 'Miễn phí hủy trước 17/12' },
  { roomType: 'Phòng Deluxe Hướng Thung Lũng', price: 7900000, taxFee: 1224000, cancellation: 'Không hoàn tiền' },
  { roomType: 'Biệt thự Hồ Bơi Riêng', price: 14500000, taxFee: 0, cancellation: '' },
];

test('so khớp tên phòng bỏ dấu và phân loại điều kiện hủy', () => {
  assert.equal(roomSimilarity('Phòng Deluxe Hướng Thung Lũng', 'phong deluxe huong thung lung'), 1);
  assert.ok(roomSimilarity('Deluxe Valley View', 'Biệt thự') < 0.2);
  assert.equal(cancellationClass('Không hoàn tiền'), 'nonrefundable');
  assert.equal(cancellationClass('Free cancellation before Dec 17'), 'free');
});

test('chấm điểm: đúng hết, bỏ sót, trích thừa và sai giá', () => {
  const perfect = scoreSample(truth.map((t) => ({ ...t })), truth);
  assert.deepEqual([perfect.tp, perfect.fp, perfect.fn], [3, 0, 0]);

  const predicted = [
    { ...truth[0] },
    { ...truth[1], price: 7000000 },                       // đúng tên, sai giá
    { roomType: 'Quảng cáo khách sạn khác', price: 999000 }, // trích thừa
  ];
  const score = scoreSample(predicted, truth);
  assert.deepEqual([score.tp, score.fp, score.fn], [2, 1, 1]);
  assert.equal(score.missed[0].roomType, 'Biệt thự Hồ Bơi Riêng');
  assert.equal(score.matches.filter((m) => !m.fields.price).length, 1);

  const s = summarize([{ score, seconds: 2 }, { score: perfect, seconds: 4 }]);
  assert.equal(s.precision, 5 / 6);
  assert.equal(s.recall, 5 / 6);
  assert.equal(Number(s.f1.toFixed(4)), Number((5 / 6).toFixed(4)));
  assert.equal(s.fieldAcc.price, 4 / 5);
  assert.equal(s.seconds, 3);
});

test('đọc ground_truth.csv có BOM và ô có dấu phẩy', () => {
  const rows = parseCsv('﻿sample_id,roomType,price\nmau_01,"Suite, hướng biển",5000000\n');
  assert.deepEqual(rows, [{ sample_id: 'mau_01', roomType: 'Suite, hướng biển', price: '5000000' }]);
});
