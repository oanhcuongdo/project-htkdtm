import assert from 'node:assert/strict';
import { after, test } from 'node:test';
import { createAiServer } from '../ai-server.js';
import {
  buildExtractionRequest,
  parseExtractionResponse,
  validateExtractionInput,
} from '../modules/price-extraction.js';

const servers = [];
const PNG_1PX = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=';

function mockSupabase(role) {
  return {
    auth: {
      async getUser(token) {
        return token === 'valid-token'
          ? { data: { user: { id: `user-${role}` } }, error: null }
          : { data: { user: null }, error: new Error('Invalid token') };
      },
    },
    from() { return this; },
    select() { return this; },
    eq() { return this; },
    async maybeSingle() { return { data: { role }, error: null }; },
  };
}

function geminiReply(payload) {
  return new Response(JSON.stringify({ candidates: [{ content: { parts: [{ text: JSON.stringify(payload) }] } }] }), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });
}

async function startServer(role, fetchImpl, options = {}) {
  const server = createAiServer({ apiKey: 'server-only-key', supabase: mockSupabase(role), fetchImpl, retryDelays: [1, 1], ...options });
  servers.push(server);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  return `http://127.0.0.1:${server.address().port}/api/ai/extract`;
}

function post(url, body, token = 'valid-token') {
  return fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
}

after(async () => {
  await Promise.all(servers.map((server) => new Promise((resolve) => server.close(resolve))));
});

test('kiểm tra đầu vào: cần đúng một ảnh hoặc một văn bản hợp lệ', () => {
  assert.throws(() => validateExtractionInput({}), /đúng một/);
  assert.throws(() => validateExtractionInput({ text: 'a', image: PNG_1PX, mimeType: 'image/png' }), /đúng một/);
  assert.throws(() => validateExtractionInput({ image: PNG_1PX, mimeType: 'image/gif' }), /PNG, JPEG/);
  assert.throws(() => validateExtractionInput({ image: 'không phải base64!', mimeType: 'image/png' }), /không hợp lệ/);
  assert.throws(() => validateExtractionInput({ image: 'A'.repeat(6_000_000), mimeType: 'image/png' }), /4 MB/);
  const input = validateExtractionInput({ text: 'Deluxe VND 2.500.000', hotel: ' Avana  Retreat ' });
  assert.equal(input.kind, 'text');
  assert.equal(input.hint.hotel, 'Avana Retreat');
});

test('yêu cầu gửi Gemini dùng chế độ JSON có schema, nhiệt độ 0 và đính kèm ảnh', () => {
  const request = buildExtractionRequest(validateExtractionInput({ image: PNG_1PX, mimeType: 'image/png', stayDate: '2026-12-20' }));
  assert.equal(request.generationConfig.responseMimeType, 'application/json');
  assert.equal(request.generationConfig.temperature, 0);
  assert.ok(request.generationConfig.responseSchema.properties.rows);
  assert.deepEqual(request.contents[0].parts[1], { inlineData: { mimeType: 'image/png', data: PNG_1PX } });
  assert.match(request.contents[0].parts[0].text, /Ngày nhận phòng: 2026-12-20/);
});

test('đọc phản hồi: quy giá nhiều đêm về giá/đêm, gắn cảnh báo độ tin cậy thấp', () => {
  const result = parseExtractionResponse({ candidates: [{ content: { parts: [{ text: JSON.stringify({
    hotel: 'Avana Retreat',
    rows: [
      { roomType: 'Deluxe Valley View', price: 5000000, taxFee: 600000, currency: 'vnd', nights: 2, cancellation: 'Miễn phí hủy', confidence: 0.95 },
      { roomType: 'Suite', price: '7.200.000', confidence: 0.4 },
    ],
    warnings: ['Một phần bảng bị cắt'],
  }) }] } }] });
  assert.equal(result.hotel, 'Avana Retreat');
  assert.equal(result.rows[0].price, 2500000);
  assert.equal(result.rows[0].taxFee, 300000);
  assert.equal(result.rows[0].currency, 'VND');
  assert.match(result.rows[0].warnings[0], /2 đêm/);
  assert.equal(result.rows[1].price, 7200000);
  assert.match(result.rows[1].warnings[0], /không chắc chắn/);
  assert.deepEqual(result.warnings, ['Một phần bảng bị cắt']);
  assert.throws(() => parseExtractionResponse({ candidates: [{ content: { parts: [{ text: 'không phải json' }] } }] }), /JSON/);
});

test('endpoint chỉ cho quản trị viên và không gọi Gemini khi bị từ chối', async () => {
  let calls = 0;
  const url = await startServer('user', async () => { calls += 1; return geminiReply({ rows: [] }); });
  const response = await post(url, { text: 'Deluxe VND 2.500.000' });
  assert.equal(response.status, 403);
  assert.equal(calls, 0);
  const unauthenticated = await post(url, { text: 'x' }, 'bad-token');
  assert.equal(unauthenticated.status, 401);
});

test('endpoint trả về các dòng giá đã trích xuất cho quản trị viên', async () => {
  let sentBody;
  const url = await startServer('admin', async (_endpoint, options) => {
    sentBody = JSON.parse(options.body);
    assert.equal(options.headers['x-goog-api-key'], 'server-only-key');
    return geminiReply({ hotel: 'Avana Retreat', rows: [{ roomType: 'Deluxe', price: 2500000, taxFee: 0, currency: 'VND', nights: 1 }] });
  });
  const response = await post(url, { image: PNG_1PX, mimeType: 'image/png', hotel: 'Avana Retreat' });
  assert.equal(response.status, 200);
  const body = await response.json();
  assert.equal(body.rows.length, 1);
  assert.equal(body.rows[0].price, 2500000);
  assert.equal(sentBody.contents[0].parts[1].inlineData.mimeType, 'image/png');
});

test('endpoint báo lỗi 400 khi thiếu đầu vào và 502 khi AI trả về sai định dạng', async () => {
  const url = await startServer('admin', async () => new Response(JSON.stringify({ candidates: [{ content: { parts: [{ text: 'xin lỗi' }] } }] }), { status: 200 }));
  assert.equal((await post(url, {})).status, 400);
  const bad = await post(url, { text: 'Deluxe 2.500.000' });
  assert.equal(bad.status, 502);
  assert.match((await bad.json()).error, /JSON/);
});

test('đọc phản hồi: bỏ phần suy nghĩ của mô hình và báo rõ khi hết giới hạn độ dài', () => {
  const result = parseExtractionResponse({ candidates: [{ content: { parts: [
    { text: 'Mình đang xem bảng giá...', thought: true },
    { text: JSON.stringify({ rows: [{ roomType: 'Deluxe', price: 2500000 }] }) },
  ] } }] });
  assert.equal(result.rows[0].price, 2500000);
  assert.throws(() => parseExtractionResponse({ candidates: [{ finishReason: 'MAX_TOKENS', content: { parts: [] } }] }), /giới hạn độ dài/);
});

test('Gemini quá tải (503): tự thử lại, hết lượt thì báo lỗi dễ hiểu', async () => {
  const overloaded = () => new Response(JSON.stringify({ error: { message: 'high demand' } }), { status: 503 });
  let calls = 0;
  const recovering = await startServer('admin', async () => {
    calls += 1;
    return calls < 3 ? overloaded() : geminiReply({ rows: [{ roomType: 'Deluxe', price: 2500000 }] });
  });
  const ok = await post(recovering, { text: 'Deluxe VND 2.500.000' });
  assert.equal(ok.status, 200);
  assert.equal(calls, 3);

  calls = 0;
  const down = await startServer('admin', async () => { calls += 1; return overloaded(); });
  const failed = await post(down, { text: 'Deluxe VND 2.500.000' });
  assert.equal(failed.status, 503);
  assert.match((await failed.json()).error, /quá tải/);
  assert.equal(calls, 3);
});

test('rớt mạng thì thử lại và báo mã lỗi; quá thời gian thì báo riêng', async () => {
  let calls = 0;
  const offline = await startServer('admin', async () => {
    calls += 1;
    throw Object.assign(new TypeError('fetch failed'), { cause: { code: 'ENOTFOUND' } });
  });
  const failed = await post(offline, { text: 'Deluxe VND 2.500.000' });
  assert.equal(failed.status, 502);
  assert.match((await failed.json()).error, /ENOTFOUND/);
  assert.equal(calls, 3);

  const slow = await startServer('admin', (url, { signal }) => new Promise((_, reject) => {
    signal.addEventListener('abort', () => reject(signal.reason));
  }), { geminiTimeoutMs: 20 });
  const timedOut = await post(slow, { text: 'Deluxe VND 2.500.000' });
  assert.equal(timedOut.status, 504);
  assert.match((await timedOut.json()).error, /không trả lời/);
});
