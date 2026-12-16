// Kiểm tra bộ mẫu đánh giá trước khi chạy evaluate_extraction.mjs (không cần key, không gọi AI).
// Người phụ trách: Trịnh Thị Vân – thu thập và tiền xử lý dữ liệu.
//
// Chạy tại thư mục nhom10-65httt/data_collection/evaluation:
//   node check_samples.mjs

import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, extname, join, parse, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { MAX_IMAGE_BYTES, MAX_TEXT_LENGTH } from '../../src/backend/modules/price-extraction.js';
import { parseCsv } from './evaluate_extraction.mjs';

const SAMPLES = join(dirname(fileURLToPath(import.meta.url)), 'samples');
const IMAGE_EXT = ['.png', '.jpg', '.jpeg', '.webp'];
const TARGET = 20;

const amountsIn = (text) => [...text.matchAll(/\d{1,3}(?:[.,  ]\d{3})+|\d{4,}/g)]
  .map((m) => Number(m[0].replace(/[^\d]/g, '')));

/** Kiểm tra một mẫu. rows: dòng đáp án; image: {name, bytes} hoặc null; text: chuỗi hoặc null. */
export function checkSample({ rows, image, text }) {
  const errors = [];
  const warnings = [];
  if (!image) errors.push('thiếu ảnh (.png/.jpg/.webp)');
  else if (image.bytes > MAX_IMAGE_BYTES) errors.push(`ảnh ${image.name} vượt quá 4 MB, hãy cắt nhỏ lại`);
  if (text === null || !text.trim()) errors.push('thiếu tệp .txt hoặc tệp rỗng');
  else {
    if (text.includes('�')) errors.push('tệp .txt không phải UTF-8 (chữ bị lỗi), hãy lưu lại bằng UTF-8');
    if (text.length > MAX_TEXT_LENGTH) errors.push(`tệp .txt dài quá ${MAX_TEXT_LENGTH} ký tự, chỉ sao chép bảng phòng`);
  }
  if (!rows.length) errors.push('chưa có đáp án trong ground_truth.csv');

  const amounts = text ? amountsIn(text) : [];
  const nights = [1, ...[...(text || '').matchAll(/(\d+)\s*(?:đêm|nights?)/gi)].map((m) => Number(m[1])).filter((n) => n > 1 && n <= 30)];
  const seen = new Set();
  rows.forEach((row, i) => {
    const where = `dòng đáp án ${i + 1}`;
    if (!row.roomType) errors.push(`${where}: thiếu tên phòng`);
    if (!/^\d+$/.test(row.price || '') || Number(row.price) <= 0) {
      errors.push(`${where}: giá "${row.price || ''}" phải là số nguyên, không có dấu chấm/phẩy`);
    } else if (amounts.length || text) {
      const price = Number(row.price);
      if (!amounts.some((a) => nights.some((n) => Math.abs(a / n - price) <= 1))) {
        warnings.push(`${where}: không thấy giá ${price} trong tệp .txt, kiểm tra gõ nhầm số hoặc nhầm mẫu`);
      }
    }
    if (!/^\d*$/.test(row.taxFee || '')) errors.push(`${where}: thuế/phí "${row.taxFee}" phải là số nguyên`);
    const key = [row.roomType, row.price, row.taxFee, row.cancellation].join('|');
    if (seen.has(key)) warnings.push(`${where}: trùng hoàn toàn với một dòng trước`);
    seen.add(key);
  });
  return { errors, warnings };
}

function main() {
  const truthFile = join(SAMPLES, 'ground_truth.csv');
  const truth = existsSync(truthFile) ? parseCsv(readFileSync(truthFile, 'utf8')) : [];
  const files = readdirSync(SAMPLES).filter((f) => f !== 'ground_truth.csv' && !f.startsWith('.'));
  const ids = [...new Set([...truth.map((r) => r.sample_id), ...files.map((f) => parse(f).name)])].filter(Boolean).sort();
  let ready = 0;
  for (const id of ids) {
    const imageName = files.find((f) => parse(f).name === id && IMAGE_EXT.includes(extname(f).toLowerCase()));
    const rows = truth.filter((r) => r.sample_id === id);
    const { errors, warnings } = checkSample({
      rows,
      image: imageName ? { name: imageName, bytes: statSync(join(SAMPLES, imageName)).size } : null,
      text: files.includes(`${id}.txt`) ? readFileSync(join(SAMPLES, `${id}.txt`), 'utf8') : null,
    });
    if (!errors.length) ready += 1;
    console.log(`${errors.length ? 'LỖI ' : warnings.length ? 'XEM ' : 'OK  '} ${id} (${rows.length} dòng đáp án)`);
    errors.forEach((m) => console.log(`       - ${m}`));
    warnings.forEach((m) => console.log(`       ? ${m}`));
  }
  console.log(`\n${ready}/${ids.length} mẫu dùng được; mục tiêu khoảng ${TARGET} mẫu.`);
  if (ready < ids.length) process.exitCode = 1;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
