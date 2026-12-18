#!/usr/bin/env node
// Công cụ quản lý dữ liệu hệ thống Hotel BI trên Supabase.
// Phụ trách: Bùi Ngọc Tùng Sơn (2351160546) - Nhóm 10 - 65HTTT.
//
// Lệnh:
//   npm run db:check                       Kiểm tra chất lượng dữ liệu 3 bảng nghiệp vụ (exit 1 nếu có lỗi mức error)
//   npm run db:check -- --md report.md     Ghi kèm báo cáo Markdown (--json report.json để ghi JSON)
//   npm run db:stats                       Hồ sơ dữ liệu: phân bố thành phố, hạng sao, nguồn, KPI tổng
//   npm run db:backup                      Sao lưu 3 bảng ra backups/<thời điểm>/ (JSON + CSV + manifest SHA-256)
//   npm run db:validate-file -- <file>     Kiểm tra trước tệp JSON giá phòng trước khi chạy `npm run ingest`
//   Thêm --log để ghi nhật ký vào bảng data_import_logs (cần SUPABASE_SERVICE_ROLE_KEY).

import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { profileData, runQualityChecks, SEVERITY, validateIngestRecords } from './modules/data-quality.js';
import { createRestClient, loadBusinessTables, loadConnectionConfig } from './modules/supabase-rest.js';

const backendDir = path.dirname(fileURLToPath(import.meta.url));
const SEVERITY_LABEL = { error: 'LỖI', warning: 'CẢNH BÁO', info: 'THÔNG TIN' };
const vnd = (value) => (value === null || value === undefined ? '-' : `${Math.round(value).toLocaleString('vi-VN')} đ`);

function parseArgs(argv) {
  const [command, ...rest] = argv;
  const options = { _: [] };
  for (let index = 0; index < rest.length; index += 1) {
    const arg = rest[index];
    if (arg === '--log') options.log = true;
    else if (arg.startsWith('--')) options[arg.slice(2)] = rest[index += 1];
    else options._.push(arg);
  }
  return { command, options };
}

function connect({ requireServiceRole = false } = {}) {
  const config = loadConnectionConfig({ requireServiceRole });
  console.log(`Kết nối: ${new URL(config.url).host} | quyền: ${config.role}\n`);
  return { client: createRestClient(config), config };
}

async function writeImportLog(client, entry) {
  try {
    await client.insert('data_import_logs', [entry]);
    console.log('Đã ghi nhật ký vào bảng data_import_logs.');
  } catch (error) {
    console.warn(`Không ghi được nhật ký (đã chạy data_integrity.sql chưa?): ${error.message}`);
  }
}

function renderQualityMarkdown(report) {
  const lines = [
    '# Báo cáo kiểm tra chất lượng dữ liệu Hotel BI',
    '',
    `- Thời điểm: ${report.generatedAt}`,
    `- Quy mô: ${report.totals.hotels} khách sạn, ${report.totals.snapshots} snapshot giá, ${report.totals.performance} bản ghi vận hành`,
    `- Kết quả: ${report.summary.passed}/${report.summary.checks} quy tắc đạt; ${report.summary.errors} lỗi, ${report.summary.warnings} cảnh báo, ${report.summary.infos} thông tin`,
    '',
    '| Mã | Mức độ | Bảng | Quy tắc | Số vi phạm |',
    '| :-- | :-- | :-- | :-- | --: |',
    ...report.issues.map((issue) => `| ${issue.code} | ${SEVERITY_LABEL[issue.severity]} | \`${issue.table}\` | ${issue.title} | ${issue.count} |`),
    '',
    '## Ví dụ bản ghi vi phạm',
    '',
  ];
  for (const issue of report.issues.filter((item) => item.count > 0)) {
    lines.push(`### ${issue.code} - ${issue.title} (${issue.count})`, '', ...issue.samples.map((sample) => `- ${sample}`), '');
  }
  return `${lines.join('\n')}\n`;
}

async function commandCheck(options) {
  const { client } = connect();
  const tables = await loadBusinessTables(client);
  const report = runQualityChecks(tables);

  console.log(`KIỂM TRA CHẤT LƯỢNG DỮ LIỆU - ${report.totals.hotels} khách sạn | ${report.totals.snapshots} snapshot | ${report.totals.performance} bản ghi vận hành`);
  console.log('='.repeat(100));
  for (const issue of report.issues) {
    const status = issue.count === 0 ? 'ĐẠT ' : SEVERITY_LABEL[issue.severity].padEnd(9);
    console.log(`[${status.padEnd(9)}] ${issue.code} ${issue.title}: ${issue.count}`);
    issue.samples.forEach((sample) => console.log(`              - ${sample}`));
  }
  console.log('='.repeat(100));
  console.log(`Tổng kết: ${report.summary.passed}/${report.summary.checks} quy tắc đạt | ${report.summary.errors} lỗi | ${report.summary.warnings} cảnh báo | ${report.summary.infos} thông tin`);

  if (options.json) await writeFile(path.resolve(options.json), JSON.stringify(report, null, 2), 'utf8');
  if (options.md) await writeFile(path.resolve(options.md), renderQualityMarkdown(report), 'utf8');
  if (options.json || options.md) console.log(`Đã ghi báo cáo: ${[options.json, options.md].filter(Boolean).join(', ')}`);

  if (options.log) {
    const { client: writer } = connect({ requireServiceRole: true });
    await writeImportLog(writer, {
      job_name: 'db:check', target_table: 'hotels,room_price_snapshots,hotel_monthly_performance',
      total_rows: report.totals.hotels + report.totals.snapshots + report.totals.performance,
      invalid_rows: report.issues.filter((issue) => issue.severity === SEVERITY.ERROR).reduce((sum, issue) => sum + issue.count, 0),
      status: report.summary.errors ? 'failed' : 'succeeded',
      details: report.summary,
    });
  }
  process.exitCode = report.summary.errors ? 1 : 0;
}

async function commandStats() {
  const { client } = connect();
  const profile = profileData(await loadBusinessTables(client));
  const { hotels, snapshots, performance } = profile;

  console.log('HỒ SƠ DỮ LIỆU HỆ THỐNG HOTEL BI');
  console.log('='.repeat(80));
  console.log(`Khách sạn: ${hotels.total} tại ${hotels.cities} thành phố | ${hotels.withEstimatedFields} khách sạn có thuộc tính ước tính`);
  console.log(`Snapshot giá: ${snapshots.total} (quan sát thực: ${snapshots.observed}, ước tính: ${snapshots.estimated} ~ ${snapshots.estimatedPct}%)`);
  console.log(`  Loại phòng khác nhau: ${snapshots.roomTypes} | Ghi nhận từ ${snapshots.capturedFrom} đến ${snapshots.capturedTo} | Giá trung vị: ${vnd(snapshots.medianPrice)}`);
  console.log(`Vận hành theo tháng: ${performance.total} bản ghi (ước tính: ${performance.estimatedPct}%) | ${performance.months} tháng (${performance.monthFrom} → ${performance.monthTo})`);
  console.log(`  Occupancy: ${performance.occupancyPct}% | ADR: ${vnd(performance.adr)} | RevPAR: ${vnd(performance.revpar)} | Doanh thu: ${(performance.revenue / 1e9).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} tỷ đ`);

  console.log('\nPhân bố theo thành phố:');
  console.table(hotels.byCity.map((row) => ({ 'Thành phố': row.city, 'Khách sạn': row.hotels, Snapshot: row.snapshots, 'Giá TB': vnd(row.avgPrice), 'Giá trung vị': vnd(row.medianPrice) })));
  console.log('Phân bố theo hạng sao:');
  console.table(hotels.byStars.map((row) => ({ 'Hạng sao': row.stars, 'Khách sạn': row.hotels })));
  console.log('Khách sạn có nhiều snapshot nhất:');
  console.table(snapshots.topHotelsBySnapshots);
}

function toCsv(rows) {
  if (!rows.length) return '';
  const columns = Object.keys(rows[0]);
  const escape = (value) => {
    if (value === null || value === undefined) return '';
    const text = Array.isArray(value) || typeof value === 'object' ? JSON.stringify(value) : String(value);
    return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  return `\uFEFF${[columns.join(','), ...rows.map((row) => columns.map((column) => escape(row[column])).join(','))].join('\r\n')}\r\n`;
}

async function commandBackup(options) {
  const { client, config } = connect();
  const tables = await loadBusinessTables(client);
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const outDir = path.resolve(options.out ?? path.join(backendDir, 'backups', stamp));
  await mkdir(outDir, { recursive: true });

  const files = [];
  const tableNames = { hotels: 'hotels', snapshots: 'room_price_snapshots', performance: 'hotel_monthly_performance' };
  for (const [key, table] of Object.entries(tableNames)) {
    for (const [extension, content] of [['json', JSON.stringify(tables[key], null, 2)], ['csv', toCsv(tables[key])]]) {
      const file = `${table}.${extension}`;
      await writeFile(path.join(outDir, file), content, 'utf8');
      files.push({ file, table, rows: tables[key].length, sha256: createHash('sha256').update(content, 'utf8').digest('hex') });
    }
  }
  const manifest = { createdAt: new Date().toISOString(), project: new URL(config.url).host, files };
  await writeFile(path.join(outDir, 'manifest.json'), JSON.stringify(manifest, null, 2), 'utf8');

  console.log(`Đã sao lưu vào: ${outDir}`);
  console.table(files.filter((item) => item.file.endsWith('.json')).map(({ table, rows }) => ({ Bảng: table, 'Số dòng': rows })));

  if (options.log) {
    const { client: writer } = connect({ requireServiceRole: true });
    await writeImportLog(writer, {
      job_name: 'db:backup', target_table: Object.values(tableNames).join(','), source_file: outDir,
      total_rows: Object.values(tables).reduce((sum, rows) => sum + rows.length, 0), status: 'succeeded', details: manifest,
    });
  }
}

async function commandValidateFile(options) {
  const [file] = options._;
  if (!file) throw new Error('Cách dùng: npm run db:validate-file -- <đường-dẫn-tệp-json>');
  const records = JSON.parse(await readFile(path.resolve(process.cwd(), file), 'utf8'));
  const { client } = connect();
  const [hotels, snapshots] = await Promise.all([
    client.selectAll('hotels', { select: 'id,name' }),
    client.selectAll('room_price_snapshots', { select: 'id,hotel_id,room_type,captured_at,source_name' }),
  ]);
  const result = validateIngestRecords(records, { hotels, snapshots });
  const total = Array.isArray(records) ? records.length : 0;

  console.log(`KIỂM TRA TRƯỚC TỆP NẠP GIÁ: ${path.basename(file)} (${total} bản ghi)`);
  console.log(`Hợp lệ: ${result.valid.length} | Lỗi: ${result.errors.length} | Cảnh báo: ${result.warnings.length}`);
  result.errors.forEach((item) => console.log(`  [LỖI] #${item.position} ${item.hotel_name || ''}: ${item.messages.join(' ')}`));
  result.warnings.forEach((item) => console.log(`  [CẢNH BÁO] #${item.position} ${item.hotel_name || ''}: ${item.messages.join(' ')}`));
  console.log(result.errors.length
    ? '\nKết luận: CHƯA ĐỦ ĐIỀU KIỆN nạp. Sửa các lỗi trên rồi chạy lại (ingest-prices.js sẽ từ chối toàn bộ tệp nếu có bản ghi lỗi).'
    : '\nKết luận: ĐỦ ĐIỀU KIỆN nạp bằng `npm run ingest -- <tệp>`.');

  if (options.log) {
    const { client: writer } = connect({ requireServiceRole: true });
    await writeImportLog(writer, {
      job_name: 'db:validate-file', target_table: 'room_price_snapshots', source_file: path.basename(file),
      total_rows: total, inserted_rows: 0, invalid_rows: result.errors.length,
      status: result.errors.length ? 'failed' : 'validated', details: { errors: result.errors, warnings: result.warnings },
    });
  }
  process.exitCode = result.errors.length ? 1 : 0;
}

const commands = { check: commandCheck, stats: commandStats, backup: commandBackup, 'validate-file': commandValidateFile };
const { command, options } = parseArgs(process.argv.slice(2));

if (!commands[command]) {
  console.log('Cách dùng: node db-tools.js <check|stats|backup|validate-file> [tùy chọn]');
  console.log('Xem chi tiết tại src/database/README.md (mục Công cụ quản lý dữ liệu).');
  process.exitCode = command ? 1 : 0;
} else {
  commands[command](options).catch((error) => {
    console.error(`Lỗi: ${error.message}`);
    process.exitCode = 2;
  });
}
