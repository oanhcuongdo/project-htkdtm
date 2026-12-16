import test from 'node:test';
import assert from 'node:assert/strict';
import { ApiCallError, cancellationClass, parseCsv, postWithRetry, roomSimilarity, scoreSample, summarize } from './evaluate_extraction.mjs';
import { checkSample } from './check_samples.mjs';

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

test('lỗi mạng/hết lượt không bị tính là AI bỏ sót, còn AI trả sai thì vẫn tính', () => {
  const ok = { score: scoreSample(truth, truth), seconds: 2 };
  const failed = { score: scoreSample([], truth), seconds: 0, error: 'lỗi' };
  const skipped = summarize([ok, { ...failed, notScored: true }]);
  assert.deepEqual([skipped.recall, skipped.scored, skipped.samples], [1, 1, 2]);
  assert.equal(summarize([ok, failed]).recall, 0.5);
});

test('gọi API: thử lại khi 429, dừng ngay khi sai key', async () => {
  const reply = (status, json) => ({ ok: status === 200, status, json: async () => json });
  let calls = 0;
  const { json } = await postWithRetry('u', {}, { baseDelay: 1, fetchImpl: async () => { calls += 1; return calls < 3 ? reply(429, {}) : reply(200, { done: true }); } });
  assert.deepEqual([json, calls], [{ done: true }, 3]);
  calls = 0;
  await assert.rejects(postWithRetry('u', {}, { baseDelay: 1, fetchImpl: async () => { calls += 1; return reply(400, {}); } }), ApiCallError);
  assert.equal(calls, 1);
});

test('kiểm tra mẫu: bắt giá gõ nhầm, thiếu tệp, chấp nhận giá chia theo số đêm', () => {
  const row = (price) => ({ roomType: 'Phòng Deluxe', price: String(price), taxFee: '0', cancellation: '' });
  const image = { name: 'mau_01.jpg', bytes: 1000 };
  assert.deepEqual(checkSample({ rows: [row(1571400)], image, text: 'Phòng Deluxe\nVND 1.571.400' }), { errors: [], warnings: [] });
  assert.match(checkSample({ rows: [row(1517400)], image, text: 'VND 1.571.400' }).warnings[0], /1517400/);
  assert.deepEqual(checkSample({ rows: [row(2500000)], image, text: '2 đêm, 2 người lớn\nVND 5.000.000' }).warnings, []);
  const bad = checkSample({ rows: [{ ...row(''), roomType: '' }], image: null, text: null });
  assert.equal(bad.errors.length, 4);
});
