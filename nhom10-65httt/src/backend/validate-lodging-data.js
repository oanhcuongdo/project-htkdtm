import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const directory = path.dirname(fileURLToPath(import.meta.url));
const datasetPath = path.join(directory, 'data', 'hcmc-lodging-register.json');

async function validateDataset() {
  const raw = await readFile(datasetPath, 'utf8');
  const dataset = JSON.parse(raw);

  if (!Array.isArray(dataset.records)) {
    throw new Error('Dữ liệu JSON không chứa mảng records hợp lệ.');
  }

  const seenNames = new Map();
  let missingNameCount = 0;
  let duplicateCount = 0;
  const fieldCompleteness = new Map();

  dataset.records.forEach((record, index) => {
    Object.entries(record).forEach(([key, value]) => {
      if (value !== null && value !== undefined && String(value).trim() !== '') {
        fieldCompleteness.set(key, (fieldCompleteness.get(key) || 0) + 1);
      }
    });

    const rawName = String(record.tenCoSoLuuTruDuLich || '').trim();
    if (!rawName) {
      missingNameCount += 1;
      return;
    }

    const normalized = rawName.normalize('NFC').toLocaleLowerCase('vi');
    if (seenNames.has(normalized)) {
      duplicateCount += 1;
    } else {
      seenNames.set(normalized, index + 1);
    }
  });

  console.log('=== BÁO CÁO KIỂM TRA DỮ LIỆU CƠ SỞ LƯU TRÚ TP.HCM ===');
  console.log(`Tổng số bản ghi gốc      : ${dataset.records.length}`);
  console.log(`Số cơ sở hợp lệ duy nhất: ${seenNames.size}`);
  console.log(`Số bản ghi trùng tên    : ${duplicateCount}`);
  console.log(`Số bản ghi thiếu tên    : ${missingNameCount}`);
  console.log('Độ đầy đủ các trường dữ liệu:');
  for (const [field, count] of [...fieldCompleteness.entries()].sort((a, b) => b[1] - a[1])) {
    const percent = ((count / dataset.records.length) * 100).toFixed(1);
    console.log(`  - ${field}: ${count}/${dataset.records.length} (${percent}%)`);
  }
}

validateDataset().catch((error) => {
  console.error('Lỗi kiểm tra dữ liệu:', error.message);
  process.exitCode = 1;
});