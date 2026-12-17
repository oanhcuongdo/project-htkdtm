// Quản lý, kiểm tra ràng buộc và nhập dữ liệu hiệu quả vận hành tháng (hotel_monthly_performance).
// Phụ trách: Bùi Ngọc Tùng Sơn (2351160546) - Nhóm 10 - 65HTTT.
// Module thuần JavaScript, tái sử dụng chuẩn hóa văn bản/tiền tệ/khớp khách sạn từ priceImport.js.

import {
  buildHotelIndex,
  cleanText,
  matchHotel,
  parseCsv,
  parseMoney,
  stripAccents,
} from './priceImport.js';

export const PERFORMANCE_TEMPLATE_COLUMNS = [
  'hotel',
  'reportMonth',
  'roomsAvailable',
  'roomsSold',
  'roomRevenue',
  'source',
];

const HEADER_ALIASES = {
  hotel: ['hotel', 'hotel_name', 'hotelname', 'khach san', 'ten khach san', 'ten co so'],
  reportMonth: ['reportmonth', 'report_month', 'month', 'thang', 'thang bao cao', 'ky bao cao'],
  roomsAvailable: ['roomsavailable', 'rooms_available', 'available', 'phong kha dung', 'phong san co', 'tong phong'],
  roomsSold: ['roomssold', 'rooms_sold', 'sold', 'phong da ban', 'phong ban'],
  roomRevenue: ['roomrevenue', 'room_revenue', 'revenue', 'doanh thu', 'doanh thu phong'],
  source: ['source', 'source_name', 'sourcename', 'nguon', 'nguon du lieu'],
};

const pad2 = (n) => String(n).padStart(2, '0');

/**
 * Chuẩn hóa tháng báo cáo về dạng YYYY-MM-01 (khớp CHECK extract(day from report_month) = 1).
 * Hỗ trợ: '2026-12', '2026-12-01', '2026-12-15', '12/2026', '01/12/2026', Date.
 */
export function normalizeReportMonth(value) {
  if (value === null || value === undefined || value === '') return null;
  if (value instanceof Date) {
    if (!Number.isFinite(value.getTime())) return null;
    return `${value.getUTCFullYear()}-${pad2(value.getUTCMonth() + 1)}-01`;
  }
  const text = cleanText(value);
  let match = text.match(/^(\d{4})[-/](\d{1,2})(?:[-/](\d{1,2}))?$/);
  if (match) {
    const year = Number(match[1]);
    const month = Number(match[2]);
    if (year >= 2020 && year <= 2100 && month >= 1 && month <= 12) {
      return `${year}-${pad2(month)}-01`;
    }
    return null;
  }
  match = text.match(/^(?:(\d{1,2})[-/])?(\d{1,2})[-/](\d{4})$/);
  if (match) {
    const month = Number(match[2]);
    const year = Number(match[3]);
    if (year >= 2020 && year <= 2100 && month >= 1 && month <= 12) {
      return `${year}-${pad2(month)}-01`;
    }
  }
  return null;
}

/** Tính trực tiếp các chỉ số KPI vận hành từ dữ liệu thô của 1 bản ghi/dòng. */
export function computeRowKpis({ roomsAvailable, roomsSold, roomRevenue }) {
  const avail = Number(roomsAvailable);
  const sold = Number(roomsSold);
  const revenue = Number(roomRevenue);
  const validAvail = Number.isFinite(avail) && avail > 0;
  const validSold = Number.isFinite(sold) && sold >= 0;
  const validRev = Number.isFinite(revenue) && revenue >= 0;

  const occupancyPct = validAvail && validSold ? Number(((sold / avail) * 100).toFixed(2)) : 0;
  const adr = validSold && sold > 0 && validRev ? Math.round(revenue / sold) : 0;
  const revpar = validAvail && validRev ? Math.round(revenue / avail) : 0;
  return { occupancyPct, adr, revpar };
}

/** Kiểm tra ràng buộc toàn vẹn & cảnh báo nghiệp vụ cho một bản ghi vận hành tháng. */
export function validatePerformanceRecord(record, { hotels = [], existingRecords = [], ignoreId = null } = {}) {
  const errors = [];
  const warnings = [];
  const hotelId = Number(record?.hotelId);
  const hotelExists = hotels.some((h) => Number(h.id) === hotelId);
  if (!Number.isFinite(hotelId) || !hotelExists) {
    errors.push('Khách sạn chưa hợp lệ hoặc không có trong danh mục.');
  }

  const reportMonth = normalizeReportMonth(record?.reportMonth ?? record?.month);
  if (!reportMonth) {
    errors.push('Tháng báo cáo không hợp lệ (cần dạng YYYY-MM hoặc YYYY-MM-01).');
  }

  const roomsAvailable = Number(record?.roomsAvailable);
  const roomsSold = Number(record?.roomsSold);
  const roomRevenue = Number(record?.roomRevenue);
  const source = cleanText(record?.source);

  if (!Number.isInteger(roomsAvailable) || roomsAvailable <= 0) {
    errors.push('Số đêm phòng khả dụng phải là số nguyên lớn hơn 0.');
  }
  if (!Number.isInteger(roomsSold) || roomsSold < 0) {
    errors.push('Số đêm phòng đã bán phải là số nguyên không âm.');
  } else if (Number.isInteger(roomsAvailable) && roomsAvailable > 0 && roomsSold > roomsAvailable) {
    errors.push('Số phòng đã bán không được vượt quá số phòng khả dụng.');
  }
  if (!Number.isFinite(roomRevenue) || roomRevenue < 0) {
    errors.push('Doanh thu phòng phải là số không âm.');
  }
  if (!source) {
    errors.push('Nguồn dữ liệu (source_name) không được để trống.');
  }

  let duplicateRecord = null;
  if (hotelExists && reportMonth) {
    duplicateRecord = existingRecords.find(
      (item) => Number(item.hotelId) === hotelId
        && normalizeReportMonth(item.month) === reportMonth
        && item.id !== ignoreId,
    ) || null;
    if (duplicateRecord) {
      errors.push(`Đã tồn tại dữ liệu tháng ${reportMonth.slice(0, 7)} cho khách sạn này.`);
    }
  }

  if (errors.length === 0) {
    const kpis = computeRowKpis({ roomsAvailable, roomsSold, roomRevenue });
    if (kpis.occupancyPct < 20 || kpis.occupancyPct > 98) {
      warnings.push(`Công suất phòng ${kpis.occupancyPct}% nằm ngoài ngưỡng phổ biến (20%–98%).`);
    }
    if (kpis.adr > 500_000_000) {
      warnings.push('ADR vượt ngưỡng 500.000.000 đ/đêm — cần kiểm tra lại đơn vị tiền tệ.');
    }
  }

  return {
    valid: errors.length === 0,
    errors,
    warnings,
    duplicateRecord,
    payload: {
      hotel_id: hotelId,
      report_month: reportMonth,
      rooms_available: roomsAvailable,
      rooms_sold: roomsSold,
      room_revenue: roomRevenue,
      source_name: source,
    },
  };
}

function nextMonthKey(ym) {
  const [y, m] = ym.split('-').map(Number);
  return m === 12 ? `${y + 1}-01` : `${y}-${pad2(m + 1)}`;
}

/** Tổng hợp sức khỏe dữ liệu vận hành tháng (phủ khách sạn, trùng kỳ, lỗi, đứt quãng tháng). */
export function buildPerformanceHealthSummary(records = [], hotels = []) {
  const seenKeys = new Set();
  let duplicatePeriods = 0;
  let invalidRows = 0;
  const byHotelMonths = new Map();
  let totalAvail = 0;
  let totalSold = 0;
  let totalRevenue = 0;

  for (const row of records) {
    const month = normalizeReportMonth(row.month);
    const key = `${row.hotelId}|${month || row.month}`;
    if (seenKeys.has(key)) duplicatePeriods += 1;
    seenKeys.add(key);

    const bad = !(Number(row.roomsAvailable) > 0)
      || Number(row.roomsSold) < 0
      || Number(row.roomsSold) > Number(row.roomsAvailable)
      || Number(row.roomRevenue) < 0
      || !month
      || !cleanText(row.source);
    if (bad) invalidRows += 1;

    if (month) {
      if (!byHotelMonths.has(row.hotelId)) byHotelMonths.set(row.hotelId, new Set());
      byHotelMonths.get(row.hotelId).add(month.slice(0, 7));
    }

    totalAvail += Number(row.roomsAvailable || 0);
    totalSold += Number(row.roomsSold || 0);
    totalRevenue += Number(row.roomRevenue || 0);
  }

  let monthGaps = 0;
  for (const monthSet of byHotelMonths.values()) {
    const sorted = [...monthSet].sort();
    if (sorted.length < 2) continue;
    for (let cur = sorted[0]; cur !== sorted[sorted.length - 1]; cur = nextMonthKey(cur)) {
      if (!monthSet.has(cur)) monthGaps += 1;
    }
  }

  const kpis = computeRowKpis({
    roomsAvailable: totalAvail,
    roomsSold: totalSold,
    roomRevenue: totalRevenue,
  });

  return {
    totalRecords: records.length,
    coveredHotels: byHotelMonths.size,
    totalHotels: hotels.length,
    duplicatePeriods,
    invalidRows,
    monthGaps,
    avgOccupancy: kpis.occupancyPct,
    avgAdr: kpis.adr,
    avgRevpar: kpis.revpar,
    totalRevenue,
  };
}

function mapPerformanceHeaders(headerRow) {
  const columnMap = {};
  const normalizedHeaders = headerRow.map((h) => stripAccents(cleanText(h)).toLowerCase());
  for (const [field, aliases] of Object.entries(HEADER_ALIASES)) {
    const idx = normalizedHeaders.findIndex((header) => aliases.some((alias) => header === alias || header.includes(alias)));
    if (idx >= 0) columnMap[field] = idx;
  }
  return columnMap;
}

function parseIntField(value) {
  if (typeof value === 'number') return Number.isFinite(value) ? Math.round(value) : null;
  const text = cleanText(value).replace(/[.,\s]/g, '');
  if (!/^-?\d+$/.test(text)) return null;
  return Number(text);
}

/** Đọc & kiểm tra bảng dữ liệu từ CSV/XLSX để nạp upsert vào hotel_monthly_performance. */
export function parsePerformanceImportTable(table, { hotels = [], existingRecords = [], defaultSource = 'Nhập thủ công từ file' } = {}) {
  if (!Array.isArray(table) || table.length < 2) {
    return { validRows: [], invalidRows: [], missingHeaders: ['Tệp cần ít nhất 1 dòng tiêu đề và 1 dòng dữ liệu.'] };
  }

  const columnMap = mapPerformanceHeaders(table[0]);
  const required = ['hotel', 'reportMonth', 'roomsAvailable', 'roomsSold', 'roomRevenue'];
  const missingHeaders = required.filter((field) => columnMap[field] === undefined);
  if (missingHeaders.length) {
    return { validRows: [], invalidRows: [], missingHeaders };
  }

  const hotelIndex = buildHotelIndex(hotels);
  const existingKeys = new Set(
    existingRecords.map((r) => `${r.hotelId}|${normalizeReportMonth(r.month)}`),
  );
  const seenInFile = new Map();
  const validRows = [];
  const invalidRows = [];

  for (let i = 1; i < table.length; i += 1) {
    const cells = table[i] || [];
    if (cells.every((cell) => cleanText(cell) === '')) continue;

    const rowNumber = i + 1;
    const rawHotel = cleanText(cells[columnMap.hotel]);
    const rawMonth = cells[columnMap.reportMonth];
    const matched = matchHotel(rawHotel, hotelIndex);
    const reportMonth = normalizeReportMonth(rawMonth);
    const roomsAvailable = parseIntField(cells[columnMap.roomsAvailable]);
    const roomsSold = parseIntField(cells[columnMap.roomsSold]);
    const roomRevenue = parseMoney(cells[columnMap.roomRevenue]);
    const source = columnMap.source !== undefined ? (cleanText(cells[columnMap.source]) || defaultSource) : defaultSource;

    const errors = [];
    if (!matched?.hotel) {
      errors.push(`Không tìm thấy khách sạn "${rawHotel || '(trống)'}".`);
    }
    if (!reportMonth) {
      errors.push(`Tháng "${cleanText(rawMonth)}" không đúng định dạng YYYY-MM.`);
    }
    if (roomsAvailable === null || roomsAvailable <= 0) {
      errors.push('roomsAvailable phải > 0.');
    }
    if (roomsSold === null || roomsSold < 0) {
      errors.push('roomsSold phải >= 0.');
    } else if (roomsAvailable !== null && roomsSold > roomsAvailable) {
      errors.push('roomsSold > roomsAvailable.');
    }
    if (roomRevenue === null || roomRevenue < 0) {
      errors.push('roomRevenue không hợp lệ.');
    }

    const key = matched?.hotel && reportMonth ? `${matched.hotel.id}|${reportMonth}` : null;
    if (key) {
      if (seenInFile.has(key)) {
        errors.push(`Trùng kỳ với dòng ${seenInFile.get(key)} trong cùng tệp.`);
      } else {
        seenInFile.set(key, rowNumber);
      }
    }

    if (errors.length) {
      invalidRows.push({ rowNumber, hotel: rawHotel, reportMonth: cleanText(rawMonth), errors });
    } else {
      const kpis = computeRowKpis({ roomsAvailable, roomsSold, roomRevenue });
      validRows.push({
        rowNumber,
        hotelName: matched.hotel.name,
        isUpdate: existingKeys.has(key),
        kpis,
        payload: {
          hotel_id: matched.hotel.id,
          report_month: reportMonth,
          rooms_available: roomsAvailable,
          rooms_sold: roomsSold,
          room_revenue: roomRevenue,
          source_name: source,
        },
      });
    }
  }

  return { validRows, invalidRows, missingHeaders: [] };
}

export function parsePerformanceCsvText(text, options) {
  return parsePerformanceImportTable(parseCsv(text), options);
}

export function buildPerformanceTemplateCsv(sampleHotel = 'Six Senses Ninh Van Bay') {
  return [
    PERFORMANCE_TEMPLATE_COLUMNS.join(','),
    `"${sampleHotel}",2026-12-01,3000,2150,18500000000,"Báo cáo vận hành nội bộ"`,
  ].join('\r\n');
}
