// Nhập & kiểm tra dữ liệu giá phòng hàng loạt (CSV/Excel) trước khi nạp vào Supabase.
// Người phụ trách: Trịnh Thị Vân – thu thập và tiền xử lý dữ liệu.
// Module thuần JavaScript (không phụ thuộc trình duyệt) để có thể kiểm thử bằng node --test.

export const MAX_PRICE = 500_000_000; // khớp ràng buộc snapshots_price_upper_bound_chk
export const OUTLIER_RATIO = 3; // giá lệch quá 3 lần trung vị cùng khách sạn -> cảnh báo
export const MAX_ROWS = 5000;

export const TEMPLATE_COLUMNS = ['hotel', 'roomType', 'price', 'taxFee', 'stayDate', 'observedDate', 'channel', 'url'];

const HEADER_ALIASES = {
  hotel: ['hotel', 'hotel_name', 'hotelname', 'khach san', 'ten khach san', 'ten co so'],
  roomType: ['roomtype', 'room_type', 'loai phong'],
  price: ['price', 'gia', 'gia phong', 'gia/dem'],
  taxFee: ['taxfee', 'tax_fee', 'thue phi', 'thue/phi'],
  currency: ['currency', 'tien te'],
  stayDate: ['staydate', 'stay_date', 'date', 'ngay luu tru', 'ngay nhan phong'],
  observedDate: ['observeddate', 'observed_date', 'captured_at', 'capturedat', 'ngay ghi nhan', 'ngay thu thap'],
  source: ['channel', 'source', 'source_name', 'sourcename', 'nguon', 'kenh'],
  sourceUrl: ['url', 'source_url', 'sourceurl', 'link', 'duong dan'],
};

export const REQUIRED_FIELDS = ['hotel', 'roomType', 'price'];

const FIELD_LABELS = {
  hotel: 'hotel (khách sạn)',
  roomType: 'roomType (loại phòng)',
  price: 'price (giá)',
};

// ---------- Chuẩn hóa ----------

export function stripAccents(value) {
  return String(value ?? '')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D');
}

export function cleanText(value) {
  if (value === null || value === undefined) return '';
  return String(value).normalize('NFC').replace(/\s+/g, ' ').trim();
}

/** Khóa so khớp chính xác: NFC, bỏ khoảng trắng thừa, chữ thường. */
export function nameKey(value) {
  return cleanText(value).toLocaleLowerCase('vi');
}

/** Khóa so khớp mềm: bỏ dấu, tiền tố "khách sạn/hotel", dấu câu. */
export function looseKey(value) {
  let key = stripAccents(nameKey(value)).toLowerCase();
  key = key.replace(/^(khach san|hotel|ks)\s+/, '');
  return key.replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
}

function headerKey(value) {
  return stripAccents(cleanText(value)).toLowerCase();
}

/** "7.500.000 đ" | "7,500,000" | 7500000 -> 7500000; trả về null nếu không đọc được. */
export function parseMoney(value) {
  if (value === null || value === undefined || value === '') return null;
  if (typeof value === 'number') return Number.isFinite(value) ? Math.round(value) : null;
  const text = cleanText(value);
  if (!/\d/.test(text) || /[a-zA-Z]{2,}/.test(stripAccents(text).replace(/vnd|dong|d\b/gi, ''))) return null;
  // Có phần thập phân dạng ",5" hoặc ".5" ở cuối với 1-2 chữ số -> bỏ phần lẻ
  const digits = text.replace(/[.,]\d{1,2}$/, '').replace(/[^\d-]/g, '');
  if (!digits || digits === '-') return null;
  const number = Number(digits);
  return Number.isFinite(number) ? number : null;
}

function pad(number) {
  return String(number).padStart(2, '0');
}

function validDate(year, month, day) {
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
}

/** Chuẩn hóa ngày về YYYY-MM-DD. Nhận Date, "2026-12-13", "13/12/2026", "13-12-2026", số serial Excel. */
export function parseDate(value) {
  if (value === null || value === undefined || value === '') return { value: null, ok: true };
  if (value instanceof Date) {
    if (!Number.isFinite(value.getTime())) return { value: null, ok: false };
    return { value: `${value.getFullYear()}-${pad(value.getMonth() + 1)}-${pad(value.getDate())}`, ok: true };
  }
  if (typeof value === 'number' && value > 20000 && value < 80000) {
    const date = new Date(Date.UTC(1899, 11, 30) + Math.round(value) * 86400000);
    return { value: date.toISOString().slice(0, 10), ok: true };
  }
  const text = cleanText(value);
  let match = text.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[T ].*)?$/);
  if (match) {
    const [, y, m, d] = match.map(Number);
    return validDate(y, m, d) ? { value: `${y}-${pad(m)}-${pad(d)}`, ok: true } : { value: null, ok: false };
  }
  match = text.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$/);
  if (match) {
    const [, d, m, y] = match.map(Number);
    return validDate(y, m, d) ? { value: `${y}-${pad(m)}-${pad(d)}`, ok: true } : { value: null, ok: false };
  }
  return { value: null, ok: false };
}

// ---------- Đọc file ----------

/** Đọc CSV: tự nhận dấu phân cách , ; hoặc tab, hỗ trợ ngoặc kép, BOM và dòng "sep=,". */
export function parseCsv(text) {
  let source = String(text ?? '').replace(/^﻿/, '');
  let delimiter = null;
  const sepLine = source.match(/^sep=(.)\r?\n/i);
  if (sepLine) {
    delimiter = sepLine[1];
    source = source.slice(sepLine[0].length);
  }
  if (!delimiter) {
    const firstLine = source.split(/\r?\n/, 1)[0] || '';
    const counts = [',', ';', '\t'].map((d) => [d, firstLine.split(d).length - 1]);
    delimiter = counts.sort((a, b) => b[1] - a[1])[0][1] > 0 ? counts[0][0] : ',';
  }

  const rows = [];
  let row = [];
  let field = '';
  let quoted = false;
  for (let i = 0; i < source.length; i += 1) {
    const char = source[i];
    if (quoted) {
      if (char === '"' && source[i + 1] === '"') { field += '"'; i += 1; }
      else if (char === '"') quoted = false;
      else field += char;
    } else if (char === '"' && field === '') quoted = true;
    else if (char === delimiter) { row.push(field); field = ''; }
    else if (char === '\n' || char === '\r') {
      if (char === '\r' && source[i + 1] === '\n') i += 1;
      row.push(field); rows.push(row); row = []; field = '';
    } else field += char;
  }
  if (field !== '' || row.length) { row.push(field); rows.push(row); }
  return rows;
}

/** Ánh xạ tiêu đề cột (tiếng Anh/tiếng Việt, có/không dấu) sang tên trường chuẩn. */
export function mapHeaders(headerRow) {
  const mapping = {};
  const unknown = [];
  (headerRow || []).forEach((header, index) => {
    const key = headerKey(header);
    if (!key) return;
    const field = Object.keys(HEADER_ALIASES).find((name) => HEADER_ALIASES[name].includes(key));
    if (field && mapping[field] === undefined) mapping[field] = index;
    else if (!field) unknown.push(cleanText(header));
  });
  const missing = REQUIRED_FIELDS.filter((field) => mapping[field] === undefined);
  return { mapping, missing, unknown };
}

/** Bảng 2 chiều (dòng đầu là tiêu đề) -> danh sách object có số dòng gốc. */
export function tableToRows(table) {
  const nonEmpty = (cells) => cells.some((cell) => cell !== null && cell !== undefined && String(cell).trim() !== '');
  const headerIndex = (table || []).findIndex(nonEmpty);
  if (headerIndex < 0) return { rows: [], missing: REQUIRED_FIELDS, unknown: [] };
  const { mapping, missing, unknown } = mapHeaders(table[headerIndex]);
  const rows = [];
  for (let i = headerIndex + 1; i < table.length; i += 1) {
    const cells = table[i] || [];
    if (!nonEmpty(cells)) continue;
    const row = { rowNumber: i + 1 };
    Object.entries(mapping).forEach(([field, column]) => { row[field] = cells[column]; });
    rows.push(row);
  }
  return { rows, missing, unknown };
}

// ---------- So khớp khách sạn ----------

function levenshtein(a, b) {
  if (a === b) return 0;
  if (!a.length) return b.length;
  if (!b.length) return a.length;
  let previous = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i += 1) {
    const current = [i];
    for (let j = 1; j <= b.length; j += 1) {
      current[j] = Math.min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    previous = current;
  }
  return previous[b.length];
}

/** Độ giống 0..1 giữa hai tên, dựa trên khóa mềm (bỏ dấu, bỏ tiền tố). */
export function similarity(a, b) {
  const x = looseKey(a);
  const y = looseKey(b);
  if (!x || !y) return 0;
  if (x === y) return 1;
  const shorter = x.length < y.length ? x : y;
  const longer = x.length < y.length ? y : x;
  const contains = shorter.length >= 4 && longer.includes(shorter) ? 0.85 : 0;
  const tokensX = new Set(x.split(' '));
  const tokensY = new Set(y.split(' '));
  const common = [...tokensX].filter((token) => tokensY.has(token)).length;
  // Tên ngắn nằm trọn trong tên dài (vd "Sofitel Metropole" ⊂ "Sofitel Legend Metropole")
  const coverage = Math.min(tokensX.size, tokensY.size) >= 2 ? (common / Math.min(tokensX.size, tokensY.size)) * 0.85 : 0;
  const tokenScore = Math.max(common / Math.max(tokensX.size, tokensY.size), coverage);
  const editScore = 1 - levenshtein(x, y) / longer.length;
  return Math.max(contains, tokenScore, editScore);
}

export function buildHotelIndex(hotels) {
  const exact = new Map();
  const loose = new Map();
  (hotels || []).forEach((hotel) => {
    exact.set(nameKey(hotel.name), hotel);
    const key = looseKey(hotel.name);
    if (!loose.has(key)) loose.set(key, []);
    loose.get(key).push(hotel);
  });
  return { exact, loose, hotels: hotels || [] };
}

/** Tìm khách sạn: khớp chính xác, khớp mềm duy nhất, hoặc gợi ý tên gần đúng nhất. */
export function matchHotel(name, index, threshold = 0.72) {
  const exact = index.exact.get(nameKey(name));
  if (exact) return { hotel: exact, how: 'exact' };
  const looseMatches = index.loose.get(looseKey(name)) || [];
  if (looseMatches.length === 1) return { hotel: looseMatches[0], how: 'loose' };
  let best = null;
  let bestScore = 0;
  let ties = 0;
  index.hotels.forEach((hotel) => {
    const score = similarity(name, hotel.name);
    if (score > bestScore + 1e-9) { best = hotel; bestScore = score; ties = 1; }
    else if (Math.abs(score - bestScore) <= 1e-9) ties += 1;
  });
  // Nhiều khách sạn giống ngang nhau (vd chỉ trùng chữ "Saigon") -> không đoán
  const suggestion = bestScore >= threshold && ties === 1 ? best : null;
  return { hotel: null, suggestion, score: bestScore };
}

// ---------- Kiểm tra ----------

function median(values) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

export function duplicateKey({ hotelId, roomType, stayDate, source, price }) {
  return [hotelId, nameKey(roomType), stayDate || '', nameKey(source), Number(price)].join('|');
}

/**
 * Kiểm tra và làm sạch từng dòng.
 * @param rows        kết quả tableToRows().rows
 * @param options     { hotels, existing (priceRecords hiện có), defaultSource, today }
 * @returns { results, summary }
 *   results[i] = { rowNumber, status: 'valid'|'invalid'|'duplicate', errors[], warnings[], input, payload }
 */
export function validateRows(rows, { hotels = [], existing = [], defaultSource = '', today = new Date() } = {}) {
  const index = buildHotelIndex(hotels);
  const seen = new Set(existing.map((record) => duplicateKey({
    hotelId: record.hotelId, roomType: record.roomType, stayDate: record.stayDate, source: record.source, price: record.price,
  })));
  const pricesByHotel = new Map();
  existing.forEach((record) => {
    if (!pricesByHotel.has(record.hotelId)) pricesByHotel.set(record.hotelId, []);
    pricesByHotel.get(record.hotelId).push(Number(record.price));
  });
  const todayText = parseDate(today).value;
  // Dòng mẫu chưa điền (không có cả loại phòng lẫn giá) -> bỏ qua, không tính là lỗi
  const isBlank = (value) => value === undefined || value === null || cleanText(value) === '';
  const filled = rows.filter((row) => !(isBlank(row.roomType) && isBlank(row.price)));
  const skipped = rows.length - filled.length;

  const results = filled.slice(0, MAX_ROWS).map((row) => {
    const errors = [];
    const warnings = [];
    const hotelName = cleanText(row.hotel);
    const roomType = cleanText(row.roomType);
    const source = cleanText(row.source) || cleanText(defaultSource);
    const currency = (cleanText(row.currency) || 'VND').toUpperCase();
    const sourceUrl = cleanText(row.sourceUrl) || null;
    const basePrice = parseMoney(row.price);
    const taxFee = row.taxFee === undefined || row.taxFee === null || row.taxFee === '' ? 0 : parseMoney(row.taxFee);
    const stay = parseDate(row.stayDate);
    const observed = parseDate(row.observedDate);
    let hotel = null;

    if (!hotelName) errors.push('Thiếu tên khách sạn');
    else {
      const match = matchHotel(hotelName, index);
      hotel = match.hotel;
      if (!hotel) {
        errors.push(match.suggestion
          ? `Không có khách sạn "${hotelName}" trong danh mục. Có phải "${match.suggestion.name}"?`
          : `Không có khách sạn "${hotelName}" trong danh mục`);
      } else if (match.how === 'loose') {
        warnings.push(`Đã khớp "${hotelName}" với "${hotel.name}"`);
      }
    }
    if (!roomType) errors.push('Thiếu loại phòng');
    if (roomType.length > 120) errors.push('Loại phòng dài quá 120 ký tự');
    if (row.price === undefined || row.price === null || cleanText(row.price) === '') errors.push('Thiếu giá');
    else if (basePrice === null) errors.push(`Giá "${cleanText(row.price)}" không phải số`);
    else if (basePrice <= 0) errors.push('Giá phải lớn hơn 0');
    if (taxFee === null || taxFee < 0) errors.push(`Thuế/phí "${cleanText(row.taxFee)}" không hợp lệ`);
    const price = basePrice !== null && taxFee !== null ? basePrice + Math.max(taxFee, 0) : null;
    if (price !== null && price > MAX_PRICE) errors.push(`Giá vượt mức tối đa ${MAX_PRICE.toLocaleString('vi-VN')} VND`);
    if (!/^[A-Z]{3}$/.test(currency)) errors.push(`Mã tiền tệ "${currency}" không hợp lệ`);
    else if (currency !== 'VND') errors.push(`Giá đang là ${currency}. Hệ thống phân tích theo VND, hãy đổi trang sang VND rồi lấy lại giá`);
    if (!stay.ok) errors.push(`Ngày lưu trú "${cleanText(row.stayDate)}" không hợp lệ`);
    if (!observed.ok) errors.push(`Ngày ghi nhận "${cleanText(row.observedDate)}" không hợp lệ`);
    if (observed.value && todayText && observed.value > todayText) errors.push('Ngày ghi nhận nằm trong tương lai');
    if (stay.value && observed.value && stay.value < observed.value) warnings.push('Ngày lưu trú trước ngày ghi nhận');
    if (!source) errors.push('Thiếu nguồn giá (cột channel/source)');
    if (sourceUrl && !/^https?:\/\//i.test(sourceUrl)) warnings.push('URL nguồn không bắt đầu bằng http(s)://');
    const notes = Array.isArray(row.notes) ? row.notes.filter(Boolean) : [];
    if (taxFee > 0) notes.unshift(`Đã cộng thuế/phí ${taxFee.toLocaleString('vi-VN')} vào giá`);
    if (Array.isArray(row.extraWarnings)) warnings.push(...row.extraWarnings.filter(Boolean));

    const payload = errors.length ? null : {
      hotel_id: hotel.id,
      room_type: roomType,
      price,
      currency,
      stay_date: stay.value,
      captured_at: observed.value ? `${observed.value}T12:00:00+07:00` : undefined,
      source_name: source,
      source_url: sourceUrl,
    };
    return {
      rowNumber: row.rowNumber,
      status: errors.length ? 'invalid' : 'valid',
      errors,
      warnings,
      input: { hotel: hotelName, roomType, price: cleanText(row.price), stayDate: cleanText(row.stayDate), source },
      hotelName: hotel?.name || hotelName,
      notes,
      payload,
    };
  });

  // Trùng lặp: trong file và với dữ liệu đã có
  results.forEach((result) => {
    if (result.status !== 'valid') return;
    const p = result.payload;
    const key = duplicateKey({ hotelId: p.hotel_id, roomType: p.room_type, stayDate: p.stay_date, source: p.source_name, price: p.price });
    if (seen.has(key)) {
      result.status = 'duplicate';
      result.errors.push('Trùng với bản ghi đã có hoặc dòng phía trên (khách sạn, loại phòng, ngày lưu trú, nguồn, giá)');
    } else {
      seen.add(key);
      if (!pricesByHotel.has(p.hotel_id)) pricesByHotel.set(p.hotel_id, []);
      pricesByHotel.get(p.hotel_id).push(p.price);
    }
  });

  // Giá bất thường so với trung vị cùng khách sạn
  results.forEach((result) => {
    if (result.status !== 'valid') return;
    const values = pricesByHotel.get(result.payload.hotel_id) || [];
    const mid = median(values);
    if (values.length >= 3 && mid && (result.payload.price > mid * OUTLIER_RATIO || result.payload.price < mid / OUTLIER_RATIO)) {
      result.warnings.push(`Giá bất thường: lệch hơn ${OUTLIER_RATIO} lần so với trung vị ${Math.round(mid).toLocaleString('vi-VN')} VND của khách sạn`);
    }
  });

  const summary = {
    total: rows.length,
    skipped,
    checked: results.length,
    truncated: filled.length > MAX_ROWS,
    valid: results.filter((r) => r.status === 'valid').length,
    invalid: results.filter((r) => r.status === 'invalid').length,
    duplicate: results.filter((r) => r.status === 'duplicate').length,
    warnings: results.filter((r) => r.status === 'valid' && r.warnings.length).length,
  };
  return { results, summary };
}

// ---------- Xuất ----------

function csvCell(value) {
  const text = value === null || value === undefined ? '' : String(value);
  return /[",\n\r;]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

const STATUS_LABELS = { valid: 'Hợp lệ', invalid: 'Lỗi', duplicate: 'Trùng' };

/** Báo cáo kiểm tra dạng CSV (UTF-8 BOM, mở được bằng Excel). */
export function buildReportCsv(results) {
  const header = ['Dòng', 'Trạng thái', 'Khách sạn', 'Loại phòng', 'Giá gốc', 'Ngày lưu trú', 'Nguồn', 'Lỗi', 'Cảnh báo', 'Ghi chú'];
  const lines = results.map((r) => [
    r.rowNumber, STATUS_LABELS[r.status], r.input.hotel, r.input.roomType, r.input.price, r.input.stayDate, r.input.source,
    r.errors.join('; '), r.warnings.join('; '), (r.notes || []).join('; '),
  ].map(csvCell).join(','));
  return `﻿sep=,\n${[header.join(','), ...lines].join('\n')}\n`;
}

/** File mẫu CSV; dòng "sep=," giúp Excel cài đặt tiếng Việt tách cột đúng. */
export function buildTemplateCsv(sampleHotel = 'Tên khách sạn trong danh mục') {
  const example = [sampleHotel, 'Deluxe', '2500000', '0', '2026-12-20', '2026-12-09', 'Booking', 'https://...'];
  return `﻿sep=,\n${TEMPLATE_COLUMNS.join(',')}\n${example.map(csvCell).join(',')}\n`;
}
