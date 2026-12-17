import assert from 'node:assert/strict';
import { after, test } from 'node:test';
import { createAiServer } from '../ai-server.js';

const servers = [];

async function startServer(options) {
  const server = createAiServer(options);
  servers.push(server);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  return `http://127.0.0.1:${server.address().port}`;
}

function mockSupabase(role = 'user') {
  return {
    auth: {
      async getUser(token) {
        return token === 'valid-token'
          ? { data: { user: { id: 'user-1' } }, error: null }
          : { data: { user: null }, error: new Error('Invalid token') };
      },
    },
    from() {
      return this;
    },
    select() {
      return this;
    },
    eq() {
      return this;
    },
    async maybeSingle() {
      return { data: { role }, error: null };
    },
  };
}

after(async () => {
  await Promise.all(servers.map((server) => new Promise((resolve) => server.close(resolve))));
});

test('rejects unauthenticated AI requests before contacting Gemini', async () => {
  let geminiCalls = 0;
  const baseUrl = await startServer({
    apiKey: 'server-only-key',
    supabase: mockSupabase(),
    fetchImpl: async () => {
      geminiCalls += 1;
      return new Response('{}');
    },
  });

  const response = await fetch(`${baseUrl}/api/ai/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ metrics: [{ hotel: 'Hotel A' }] }),
  });

  assert.equal(response.status, 401);
  assert.equal(geminiCalls, 0);
});

test('uses the verified Supabase role and keeps the Gemini key out of the URL', async () => {
  let requestedUrl;
  let requestOptions;
  const baseUrl = await startServer({
    apiKey: 'server-only-key',
    createSupabaseForToken: (token) => {
      assert.equal(token, 'valid-token');
      return mockSupabase('admin');
    },
    fetchImpl: async (url, options) => {
      requestedUrl = url;
      requestOptions = options;
      return new Response(JSON.stringify({
        candidates: [{ content: { parts: [{ text: 'Phân tích quản trị.' }] } }],
      }));
    },
  });

  const response = await fetch(`${baseUrl}/api/ai/analyze`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer valid-token',
    },
    body: JSON.stringify({
      metrics: [{ hotel: 'Hotel A', adr: 100 }],
      question: '',
      role: 'user',
    }),
  });
  const result = await response.json();
  const geminiPayload = JSON.parse(requestOptions.body);

  assert.equal(response.status, 200);
  assert.equal(result.reply, 'Phân tích quản trị.');
  assert.equal(requestOptions.headers['x-goog-api-key'], 'server-only-key');
  assert.equal(requestedUrl.includes('server-only-key'), false);
  assert.match(requestedUrl, /models\/gemini-4-hydrogen:generateContent$/);
  assert.match(geminiPayload.contents[0].parts[0].text, /cấp quản trị/);
});

test('rejects oversized metric arrays without calling Gemini', async () => {
  let geminiCalls = 0;
  const baseUrl = await startServer({
    apiKey: 'server-only-key',
    supabase: mockSupabase(),
    fetchImpl: async () => {
      geminiCalls += 1;
      return new Response('{}');
    },
  });

  const response = await fetch(`${baseUrl}/api/ai/analyze`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer valid-token',
    },
    body: JSON.stringify({ metrics: Array.from({ length: 16 }, () => ({})) }),
  });

  assert.equal(response.status, 400);
  assert.equal(geminiCalls, 0);
});

test('falls back to backup Gemini model when primary model returns 503', async () => {
  const calledModels = [];
  const baseUrl = await startServer({
    apiKey: 'server-only-key',
    supabase: mockSupabase('user'),
    fallbackModels: ['gemini-3.5-flash-lite'],
    fetchImpl: async (url) => {
      calledModels.push(url);
      if (url.includes('gemini-4-hydrogen')) {
        return new Response(JSON.stringify({
          error: { code: 503, message: 'High demand' },
        }), { status: 503 });
      }
      return new Response(JSON.stringify({
        candidates: [{ content: { parts: [{ text: 'Phân tích dự phòng.' }] } }],
      }));
    },
  });

  const response = await fetch(`${baseUrl}/api/ai/analyze`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer valid-token',
    },
    body: JSON.stringify({ metrics: [{ hotel: 'Hotel A', adr: 100 }] }),
  });
  const result = await response.json();

  assert.equal(response.status, 200);
  assert.equal(result.reply, 'Phân tích dự phòng.');
  assert.equal(calledModels.length, 2);
  assert.match(calledModels[0], /models\/gemini-4-hydrogen:generateContent$/);
  assert.match(calledModels[1], /models\/gemini-3\.5-flash-lite:generateContent$/);
});
