// Đánh giá & so sánh các phương pháp trích xuất giá phòng từ trang đặt phòng.
// Người phụ trách: Trịnh Thị Vân – thu thập và tiền xử lý dữ liệu.
//
// Phương pháp so sánh:
//   ai_image  – Gemini đọc ảnh chụp màn hình        (samples/<id>.png|jpg|webp)
//   ai_text   – Gemini đọc văn bản sao chép trang    (samples/<id>.txt)
//   rule_text – Quy tắc/regex, không dùng AI          (samples/<id>.txt)
//
// Đáp án đúng (do người kiểm tra ghi tay): samples/ground_truth.csv
//
// Chạy tại thư mục nhom10-65httt/data_collection/evaluation:
//   node evaluate_extraction.mjs                 # cần GEMINI_API_KEY trong src/backend/.env
//   node evaluate_extraction.mjs --rules-only    # chỉ chạy phương pháp quy tắc (không cần key)
//   node check_samples.mjs                       # kiểm tra bộ mẫu trước khi chạy
//   node evaluate_extraction.mjs --delay 4000    # nghỉ giữa các lần gọi AI (tránh giới hạn lượt)
//
// Kết quả: results/evaluation_report.md, results/rows.csv

import { readFileSync, readdirSync, existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  buildExtractionRequest,
  parseExtractionResponse,
  validateExtractionInput,
} from '../../src/backend/modules/price-extraction.js';
import { extractPricesFromText } from '../../src/frontend/src/services/priceTextExtraction.js';

const HERE = dirname(fileURLToPath(import.meta.url));
const DEFAULT_MODEL = 'gemini-3.5-flash-lite'; // cùng mặc định với src/backend/start-ai-server.js
const SAMPLES = join(HERE, 'samples');
const RESULTS = join(HERE, 'results');
const IMAGE_TYPES = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp' };
const PRICE_TOLERANCE = 0.01; // giá lệch ≤ 1% coi là đúng (làm tròn)

// ---------- Tiện ích ----------

function argValue(name, fallback) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? process.argv[i + 1] : fallback;
}

function loadEnv(file) {
  if (!existsSync(file)) return {};
  return Object.fromEntries(readFileSync(file, 'utf8').split(/\r?\n/)
    .map((line) => line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/))
    .filter(Boolean)
    .map(([, key, value]) => [key, value.replace(/^["']|["']$/g, '')]));
}

export function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = '';
  let quoted = false;
  const src = String(text).replace(/^﻿/, '');
  for (let i = 0; i < src.length; i += 1) {
    const c = src[i];
    if (quoted) {
      if (c === '"' && src[i + 1] === '"') { field += '"'; i += 1; } else if (c === '"') quoted = false; else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ',') { row.push(field); field = ''; } else if (c === '\n' || c === '\r') {
      if (c === '\r' && src[i + 1] === '\n') i += 1;
      row.push(field); rows.push(row); row = []; field = '';
    } else field += c;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  const [header, ...body] = rows.filter((r) => r.some((cell) => cell.trim()));
  return body.map((r) => Object.fromEntries(header.map((h, i) => [h.trim(), (r[i] ?? '').trim()])));
}

const csvCell = (v) => {
  const s = v === null || v === undefined ? '' : String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

function normalizeName(value) {
  return String(value || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/gi, 'd')
    .toLowerCase().replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
}

/** Độ giống tên phòng 0..1 (Jaccard theo từ, đã bỏ dấu). */
export function roomSimilarity(a, b) {
  const x = new Set(normalizeName(a).split(' ').filter(Boolean));
  const y = new Set(normalizeName(b).split(' ').filter(Boolean));
  if (!x.size || !y.size) return 0;
  const common = [...x].filter((t) => y.has(t)).length;
  return common / new Set([...x, ...y]).size;
}

/** Quy điều kiện hủy về 3 nhóm để so sánh: free / nonrefundable / other. */
export function cancellationClass(value) {
  const s = normalizeName(value);
  if (!s) return '';
  if (/khong hoan|non ?refundable|no refund/.test(s)) return 'nonrefundable';
  if (/mien phi huy|free cancel|huy mien phi/.test(s)) return 'free';
  return 'other';
}

const priceOk = (pred, truth) => truth > 0 && pred > 0 && Math.abs(pred - truth) / truth <= PRICE_TOLERANCE;

/**
 * Ghép dòng dự đoán với dòng đáp án (tham lam theo điểm), rồi chấm.
 * Một cặp được tính là khớp (true positive) khi giá đúng, hoặc tên phòng giống ≥ 0.5.
 */
export function scoreSample(predicted, truth) {
  const pairs = [];
  predicted.forEach((p, i) => truth.forEach((t, j) => {
    const sim = roomSimilarity(p.roomType, t.roomType);
    const score = (priceOk(p.price, t.price) ? 1 : 0) + sim;
    if (priceOk(p.price, t.price) || sim >= 0.5) pairs.push({ i, j, score, sim });
  }));
  pairs.sort((a, b) => b.score - a.score);
  const usedP = new Set();
  const usedT = new Set();
  const matches = [];
  pairs.forEach((pair) => {
    if (usedP.has(pair.i) || usedT.has(pair.j)) return;
    usedP.add(pair.i); usedT.add(pair.j);
    const p = predicted[pair.i];
    const t = truth[pair.j];
    matches.push({
      predicted: p,
      truth: t,
      fields: {
        roomType: pair.sim >= 0.8,
        price: priceOk(p.price, t.price),
        taxFee: Math.abs((p.taxFee || 0) - (t.taxFee || 0)) <= Math.max(1000, (t.taxFee || 0) * PRICE_TOLERANCE),
        cancellation: !t.cancellation || cancellationClass(p.cancellation) === cancellationClass(t.cancellation),
      },
    });
  });
  return {
    tp: matches.length,
    fp: predicted.length - matches.length,
    fn: truth.length - matches.length,
    matches,
    missed: truth.filter((_, j) => !usedT.has(j)),
    extra: predicted.filter((_, i) => !usedP.has(i)),
  };
}

export function summarize(allResults) {
  // Lần gọi không tới được AI (mất mạng, hết lượt) không phản ánh chất lượng trích xuất -> không chấm
  const results = allResults.filter((r) => !r.notScored);
  const tp = results.reduce((s, r) => s + r.score.tp, 0);
  const fp = results.reduce((s, r) => s + r.score.fp, 0);
  const fn = results.reduce((s, r) => s + r.score.fn, 0);
  const precision = tp + fp ? tp / (tp + fp) : 0;
  const recall = tp + fn ? tp / (tp + fn) : 0;
  const f1 = precision + recall ? (2 * precision * recall) / (precision + recall) : 0;
  const matches = results.flatMap((r) => r.score.matches);
  const fieldAcc = Object.fromEntries(['roomType', 'price', 'taxFee', 'cancellation']
    .map((f) => [f, matches.length ? matches.filter((m) => m.fields[f]).length / matches.length : 0]));
  const truthRows = tp + fn;
  const exactRows = matches.filter((m) => m.fields.price && m.fields.taxFee).length;
  const okRuns = results.filter((r) => !r.error);
  return {
    samples: allResults.length,
    scored: results.length,
    errors: allResults.length - okRuns.length,
    tp, fp, fn, precision, recall, f1,
    fieldAcc,
    usableRate: truthRows ? exactRows / truthRows : 0, // tỉ lệ dòng đáp án lấy được đúng giá + thuế
    seconds: okRuns.length ? okRuns.reduce((s, r) => s + r.seconds, 0) / okRuns.length : 0,
  };
}

// ---------- Chạy các phương pháp ----------

/** Lỗi hạ tầng khi gọi AI: mất mạng, quá thời gian, HTTP lỗi (khác với AI trả kết quả sai). */
export class ApiCallError extends Error {}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/**
 * Gọi API, tự thử lại khi bị giới hạn lượt (429), máy chủ lỗi (5xx) hoặc lỗi mạng.
 * seconds chỉ tính lần gọi thành công, không gồm thời gian chờ thử lại.
 */
export async function postWithRetry(url, options, { fetchImpl = fetch, retries = 3, baseDelay = 15000, timeoutMs = 90000 } = {}) {
  for (let attempt = 0; ; attempt += 1) {
    let retryable = true;
    let message;
    const started = performance.now();
    try {
      // eslint-disable-next-line no-await-in-loop
      const response = await fetchImpl(url, { ...options, signal: AbortSignal.timeout(timeoutMs) });
      const json = await response.json().catch(() => null); // eslint-disable-line no-await-in-loop
      if (response.ok && json) return { json, seconds: (performance.now() - started) / 1000 };
      retryable = response.ok || response.status === 429 || response.status >= 500;
      message = json?.error?.message || `Gemini HTTP ${response.status}`;
    } catch (error) {
      message = error.message;
    }
    if (!retryable || attempt >= retries) throw new ApiCallError(message);
    const wait = baseDelay * 2 ** attempt;
    console.log(`  ... ${message.slice(0, 120)} -> thử lại sau ${wait / 1000}s`);
    await sleep(wait); // eslint-disable-line no-await-in-loop
  }
}

async function runGemini(input, apiKey, model) {
  const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`;
  const body = JSON.stringify(buildExtractionRequest(validateExtractionInput(input)));
  const { json, seconds } = await postWithRetry(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'x-goog-api-key': apiKey },
    body,
  });
  return { rows: parseExtractionResponse(json).rows, seconds };
}

const pct = (v) => `${(v * 100).toFixed(1)}%`;

async function main() {
  const rulesOnly = process.argv.includes('--rules-only');
  const delay = Number(argValue('--delay', 2500));
  const env = { ...loadEnv(resolve(HERE, '../../src/backend/.env')), ...process.env };
  const apiKey = env.GEMINI_API_KEY;
  const model = (env.GEMINI_MODEL || '').trim() || DEFAULT_MODEL; // đánh giá đúng model mà web đang dùng, không tự đổi sang model dự phòng
  if (!rulesOnly && !apiKey) {
    console.error('Thiếu GEMINI_API_KEY trong src/backend/.env. Dùng --rules-only để chỉ chạy phương pháp quy tắc.');
    process.exit(1);
  }
  const truthFile = join(SAMPLES, 'ground_truth.csv');
  if (!existsSync(truthFile)) {
    console.error('Chưa có samples/ground_truth.csv. Xem README.md trong thư mục evaluation.');
    process.exit(1);
  }

  const truthBySample = new Map();
  parseCsv(readFileSync(truthFile, 'utf8')).forEach((row) => {
    if (!row.sample_id || !row.price) return;
    if (!truthBySample.has(row.sample_id)) truthBySample.set(row.sample_id, []);
    truthBySample.get(row.sample_id).push({
      roomType: row.roomType,
      price: Number(String(row.price).replace(/[^\d]/g, '')),
      taxFee: Number(String(row.taxFee || '0').replace(/[^\d]/g, '')) || 0,
      cancellation: row.cancellation || '',
    });
  });
  const files = readdirSync(SAMPLES);
  const runs = [];
  for (const [id, truth] of truthBySample) {
    const imageFile = files.find((f) => f.startsWith(`${id}.`) && IMAGE_TYPES[extname(f).toLowerCase()]);
    const textFile = files.find((f) => f === `${id}.txt`);
    const text = textFile ? readFileSync(join(SAMPLES, textFile), 'utf8') : null;
    const methods = [];
    if (imageFile && !rulesOnly) methods.push(['ai_image', () => runGemini({ image: readFileSync(join(SAMPLES, imageFile)).toString('base64'), mimeType: IMAGE_TYPES[extname(imageFile).toLowerCase()] }, apiKey, model)]);
    if (text && !rulesOnly) methods.push(['ai_text', () => runGemini({ text }, apiKey, model)]);
    if (text) methods.push(['rule_text', async () => extractPricesFromText(text)]);

    for (const [method, run] of methods) {
      const started = performance.now();
      let predicted = [];
      let callSeconds;
      let error = null;
      let notScored = false;
      try {
        // eslint-disable-next-line no-await-in-loop
        ({ rows: predicted, seconds: callSeconds } = await run());
      } catch (e) {
        error = e.message;
        notScored = e instanceof ApiCallError;
      }
      const seconds = callSeconds ?? (performance.now() - started) / 1000;
      const result = { id, method, seconds, error, notScored, score: scoreSample(predicted, truth) };
      runs.push(result);
      console.log(`${id.padEnd(12)} ${method.padEnd(10)} ${error ? `LỖI: ${error}` : `TP ${result.score.tp} FP ${result.score.fp} FN ${result.score.fn} (${seconds.toFixed(1)}s)`}`);
      if (method !== 'rule_text' && delay) await new Promise((r) => setTimeout(r, delay)); // eslint-disable-line no-await-in-loop
    }
  }
  if (!runs.length) {
    console.error('Không có mẫu nào có ảnh hoặc văn bản tương ứng với ground_truth.csv.');
    process.exit(1);
  }

  const methods = [...new Set(runs.map((r) => r.method))];
  const labels = { ai_image: 'AI – ảnh chụp màn hình', ai_text: 'AI – văn bản', rule_text: 'Quy tắc (không AI)' };
  const table = methods.map((m) => [m, summarize(runs.filter((r) => r.method === m))]);
  const best = table.filter(([, s]) => s.scored).sort((a, b) => b[1].f1 - a[1].f1)[0];

  mkdirSync(RESULTS, { recursive: true });
  const md = [
    '# Đánh giá phương pháp trích xuất giá phòng',
    '',
    `- Ngày chạy: ${new Date().toISOString().slice(0, 10)}`,
    `- Mô hình AI: \`${model}\` (nhiệt độ 0, đầu ra JSON có schema)`,
    `- Số mẫu: ${truthBySample.size} trang, ${[...truthBySample.values()].reduce((s, t) => s + t.length, 0)} dòng giá đáp án`,
    `- Giá đúng: lệch ≤ ${PRICE_TOLERANCE * 100}% so với đáp án`,
    '',
    '## Kết quả tổng hợp',
    '',
    '| Phương pháp | Mẫu | Precision | Recall | F1 | Đúng tên phòng | Đúng giá | Đúng thuế/phí | Đúng điều kiện hủy | Dòng dùng được ngay | Thời gian TB |',
    '| :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |',
    ...table.map(([m, s]) => (!s.scored ? `| ${labels[m]} | 0/${s.samples} |${' - |'.repeat(9)}` : `| ${labels[m]} | ${s.scored}/${s.samples} | ${pct(s.precision)} | ${pct(s.recall)} | **${pct(s.f1)}** | ${pct(s.fieldAcc.roomType)} | ${pct(s.fieldAcc.price)} | ${pct(s.fieldAcc.taxFee)} | ${pct(s.fieldAcc.cancellation)} | ${pct(s.usableRate)} | ${s.seconds.toFixed(1)} s |`)),
    '',
    best ? `**Phương pháp tốt nhất theo F1:** ${labels[best[0]]} (F1 = ${pct(best[1].f1)}).` : 'Chưa có lần chạy nào được chấm.',
    '',
    ...(runs.some((r) => r.notScored) ? ['> **Lưu ý:** có lần gọi AI bị lỗi mạng/hết lượt nên không được chấm (xem cột Mẫu). Các phương pháp chưa được so trên cùng bộ mẫu; hãy chạy lại trước khi đưa số liệu vào báo cáo.', ''] : []),
    '## Cách đọc chỉ số',
    '',
    '- **Precision**: trong các dòng phương pháp trích ra, bao nhiêu % là dòng giá có thật trên trang (trích thừa/bịa làm giảm chỉ số này).',
    '- **Recall**: trong các dòng giá có trên trang, phương pháp lấy được bao nhiêu % (bỏ sót làm giảm chỉ số này).',
    '- **F1**: trung bình điều hòa của Precision và Recall.',
    '- **Đúng giá / thuế / tên / điều kiện hủy**: tỉ lệ đúng từng trường, tính trên các dòng đã ghép được với đáp án.',
    '- **Dòng dùng được ngay**: % dòng đáp án được trích đúng cả giá lẫn thuế/phí, tức có thể nạp mà không phải sửa tay.',
    '',
    '## Lỗi theo từng mẫu',
    '',
    '| Mẫu | Phương pháp | Bỏ sót | Trích thừa | Sai giá | Ghi chú |',
    '| :--- | :--- | :-: | :-: | :-: | :--- |',
    ...runs.map((r) => `| ${r.id} | ${labels[r.method]} | ${r.notScored ? '-' : r.score.fn} | ${r.notScored ? '-' : r.score.fp} | ${r.notScored ? '-' : r.score.matches.filter((m) => !m.fields.price).length} | ${r.error ? `Lỗi: ${r.error}` : r.score.missed.map((t) => `thiếu "${t.roomType}"`).slice(0, 2).join('; ')} |`),
    '',
  ].join('\n');
  writeFileSync(join(RESULTS, 'evaluation_report.md'), md, 'utf8');

  const rows = [['sample_id', 'method', 'status', 'truth_roomType', 'pred_roomType', 'truth_price', 'pred_price', 'truth_taxFee', 'pred_taxFee', 'price_ok', 'tax_ok', 'room_ok', 'cancel_ok']];
  runs.filter((r) => !r.notScored).forEach((r) => {
    r.score.matches.forEach((m) => rows.push([r.id, r.method, 'matched', m.truth.roomType, m.predicted.roomType, m.truth.price, m.predicted.price, m.truth.taxFee, m.predicted.taxFee, m.fields.price, m.fields.taxFee, m.fields.roomType, m.fields.cancellation]));
    r.score.missed.forEach((t) => rows.push([r.id, r.method, 'missed', t.roomType, '', t.price, '', t.taxFee, '', '', '', '', '']));
    r.score.extra.forEach((p) => rows.push([r.id, r.method, 'extra', '', p.roomType, '', p.price, '', p.taxFee, '', '', '', '']));
  });
  writeFileSync(join(RESULTS, 'rows.csv'), `﻿${rows.map((r) => r.map(csvCell).join(',')).join('\n')}\n`, 'utf8');

  console.log(`\n${md.split('## Cách đọc')[0]}`);
  console.log(`Đã ghi ${join('results', 'evaluation_report.md')} và ${join('results', 'rows.csv')}`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((error) => {
    console.error(error);
    process.exit(1);
  });
}
