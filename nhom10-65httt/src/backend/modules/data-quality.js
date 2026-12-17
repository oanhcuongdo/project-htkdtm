// Quy tắc kiểm tra chất lượng dữ liệu cho CSDL Supabase của hệ thống Hotel BI.
// Phụ trách: Bùi Ngọc Tùng Sơn (2351160546) - Nhóm 10 - 65HTTT.
//
// Module chỉ chứa hàm thuần (không gọi mạng) để có thể kiểm thử độc lập bằng `node --test`.
// Dữ liệu đầu vào có cùng tên cột với các bảng trong `src/database/supabase/schema.sql`.

export const SEVERITY = Object.freeze({ ERROR: 'error', WARNING: 'warning', INFO: 'info' });

const SEVERITY_ORDER = { error: 0, warning: 1, info: 2 };
const ESTIMATE_MARKER = 'ƯỚC TÍNH';
const UNKNOWN_ROOM_PATTERNS = ['chưa rõ', 'không rõ', 'unknown', 'n/a'];

// Ngưỡng nghiệp vụ dùng chung giữa công cụ Node.js và `data_quality_checks.sql`.
export const THRESHOLDS = Object.freeze({
  maxPriceVnd: 500_000_000, // Giá 1 đêm vượt 500 triệu VNĐ được xem là lỗi nhập liệu.
  priceOutlierRatio: 3, // Giá lệch quá 3 lần so với trung vị của chính khách sạn.
  adrToSnapshotRatio: { min: 0.3, max: 3 }, // ADR so với giá snapshot trung bình.
  occupancyPct: { min: 20, max: 98 }, // Công suất phòng bất thường.
  sampleSize: 5, // Số bản ghi minh họa hiển thị cho mỗi lỗi.
});

export function normalizeText(value) {
  return String(value ?? '').normalize('NFC').trim().replace(/\s+/g, ' ');
}

export function normalizeKey(value) {
  return normalizeText(value).toLocaleLowerCase('vi');
}

export function foldDiacritics(value) {
  return normalizeText(value)
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .toLowerCase();
}

// Khóa so sánh tên thành phố: bỏ dấu, bỏ tiền tố "TP." / "Thành phố", bỏ ký tự đặc biệt.
export function cityKey(value) {
  return foldDiacritics(value)
    .replace(/^(tp\.?|thanh pho)\s*/, '')
    .replace(/[^a-z0-9]/g, '');
}

export function isEstimatedSource(sourceName) {
  return normalizeText(sourceName).toLocaleUpperCase('vi').includes(ESTIMATE_MARKER);
}

export function isUnknownRoomType(roomType) {
  const key = normalizeKey(roomType);
  return !key || UNKNOWN_ROOM_PATTERNS.some((pattern) => key.includes(pattern));
}

export function toDateOnly(value) {
  if (!value) return null;
  const parsed = new Date(value);
  return Number.isFinite(parsed.getTime()) ? parsed.toISOString().slice(0, 10) : null;
}

export function median(values) {
  const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (!sorted.length) return null;
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

export function round(value, digits = 2) {
  if (!Number.isFinite(value)) return null;
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

function monthKey(value) {
  const date = toDateOnly(value);
  return date ? date.slice(0, 7) : null;
}

function nextMonth(key) {
  const [year, month] = key.split('-').map(Number);
  return month === 12 ? `${year + 1}-01` : `${year}-${String(month + 1).padStart(2, '0')}`;
}

function groupBy(rows, keyFn) {
  const groups = new Map();
  for (const row of rows) {
    const key = keyFn(row);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(row);
  }
  return groups;
}

function createCollector(sampleSize) {
  const issues = [];
  return {
    issues,
    add(code, severity, table, title, rows, describe = (row) => row) {
      issues.push({
        code,
        severity,
        table,
        title,
        count: rows.length,
        samples: rows.slice(0, sampleSize).map(describe),
      });
    },
  };
}

function hotelLabel(hotelsById, hotelId) {
  const hotel = hotelsById.get(hotelId);
  return hotel ? `${hotel.name} (#${hotelId})` : `hotel_id=${hotelId}`;
}

/**
 * Chạy toàn bộ quy tắc kiểm tra chất lượng dữ liệu.
 * @param {{hotels: object[], snapshots: object[], performance: object[], now?: Date, thresholds?: object}} input
 */
export function runQualityChecks({ hotels = [], snapshots = [], performance = [], now = new Date(), thresholds = THRESHOLDS }) {
  const { issues, add } = createCollector(thresholds.sampleSize);
  const hotelsById = new Map(hotels.map((hotel) => [hotel.id, hotel]));
  const label = (hotelId) => hotelLabel(hotelsById, hotelId);
  const today = now.toISOString().slice(0, 10);

  // ---------------------------------------------------------------- hotels
  add('H01', SEVERITY.ERROR, 'hotels', 'Tên hoặc thành phố khách sạn bị trống',
    hotels.filter((hotel) => !normalizeText(hotel.name) || !normalizeText(hotel.city)),
    (hotel) => `#${hotel.id} name="${hotel.name ?? ''}" city="${hotel.city ?? ''}"`);

  const nameGroups = groupBy(hotels, (hotel) => foldDiacritics(hotel.name).replace(/[^a-z0-9]/g, ''));
  const nearDuplicateNames = [...nameGroups.values()].filter((group) => group.length > 1);
  add('H02', SEVERITY.ERROR, 'hotels', 'Tên khách sạn trùng/gần trùng (khác dấu, khoảng trắng, ký tự đặc biệt)',
    nearDuplicateNames, (group) => group.map((hotel) => `${hotel.name} (#${hotel.id})`).join(' | '));

  add('H03', SEVERITY.ERROR, 'hotels', 'Hạng sao ngoài 1-5 hoặc điểm đánh giá ngoài 0-5',
    hotels.filter((hotel) => (hotel.stars !== null && hotel.stars !== undefined && (hotel.stars < 1 || hotel.stars > 5))
      || (hotel.rating !== null && hotel.rating !== undefined && (Number(hotel.rating) < 0 || Number(hotel.rating) > 5))),
    (hotel) => `${label(hotel.id)} stars=${hotel.stars} rating=${hotel.rating}`);

  add('H04', SEVERITY.WARNING, 'hotels', 'Thiếu thuộc tính phân tích (khu vực, hạng sao, điểm đánh giá hoặc loại phòng)',
    hotels.filter((hotel) => !normalizeText(hotel.area) || !hotel.stars || hotel.rating === null || hotel.rating === undefined
      || !Array.isArray(hotel.room_types) || hotel.room_types.length === 0),
    (hotel) => {
      const missing = [];
      if (!normalizeText(hotel.area)) missing.push('area');
      if (!hotel.stars) missing.push('stars');
      if (hotel.rating === null || hotel.rating === undefined) missing.push('rating');
      if (!Array.isArray(hotel.room_types) || hotel.room_types.length === 0) missing.push('room_types');
      return `${label(hotel.id)} thiếu: ${missing.join(', ')}`;
    });

  add('H05', SEVERITY.WARNING, 'hotels', 'Có điểm đánh giá nhưng thiếu đường dẫn nguồn (rating_source_url)',
    hotels.filter((hotel) => hotel.rating !== null && hotel.rating !== undefined && !normalizeText(hotel.rating_source_url)),
    (hotel) => label(hotel.id));

  const cityGroups = groupBy(hotels.filter((hotel) => normalizeText(hotel.city)), (hotel) => cityKey(hotel.city));
  const inconsistentCities = [...cityGroups.values()]
    .map((group) => [...new Set(group.map((hotel) => normalizeText(hotel.city)))])
    .filter((spellings) => spellings.length > 1);
  add('H06', SEVERITY.WARNING, 'hotels', 'Một thành phố được ghi theo nhiều cách khác nhau',
    inconsistentCities, (spellings) => spellings.join(' | '));

  const hotelIdsWithPrices = new Set(snapshots.map((row) => row.hotel_id));
  const hotelIdsWithPerformance = new Set(performance.map((row) => row.hotel_id));
  add('H07', SEVERITY.WARNING, 'hotels', 'Khách sạn chưa có snapshot giá phòng nào',
    hotels.filter((hotel) => !hotelIdsWithPrices.has(hotel.id)), (hotel) => label(hotel.id));
  add('H08', SEVERITY.WARNING, 'hotels', 'Khách sạn chưa có dữ liệu hiệu quả kinh doanh theo tháng',
    hotels.filter((hotel) => !hotelIdsWithPerformance.has(hotel.id)), (hotel) => label(hotel.id));

  add('H09', SEVERITY.INFO, 'hotels', 'Khách sạn có thuộc tính được gắn nhãn ước tính (estimated_fields)',
    hotels.filter((hotel) => Array.isArray(hotel.estimated_fields) && hotel.estimated_fields.length > 0),
    (hotel) => `${label(hotel.id)}: ${hotel.estimated_fields.join(', ')}`);

  // ---------------------------------------------------- room_price_snapshots
  add('P01', SEVERITY.ERROR, 'room_price_snapshots', 'Snapshot tham chiếu khách sạn không tồn tại (mồ côi)',
    snapshots.filter((row) => !hotelsById.has(row.hotel_id)), (row) => `#${row.id} hotel_id=${row.hotel_id}`);

  add('P02', SEVERITY.ERROR, 'room_price_snapshots', `Giá không hợp lệ (<= 0 hoặc > ${thresholds.maxPriceVnd.toLocaleString('vi-VN')} VNĐ)`,
    snapshots.filter((row) => !Number.isFinite(Number(row.price)) || Number(row.price) <= 0 || Number(row.price) > thresholds.maxPriceVnd),
    (row) => `#${row.id} ${label(row.hotel_id)} price=${row.price}`);

  const snapshotGroups = groupBy(snapshots, (row) => [row.hotel_id, normalizeKey(row.room_type), toDateOnly(row.captured_at), normalizeKey(row.source_name)].join('|'));
  const duplicateSnapshots = [...snapshotGroups.values()].filter((group) => group.length > 1);
  add('P03', SEVERITY.ERROR, 'room_price_snapshots', 'Snapshot trùng lặp (cùng khách sạn, loại phòng, ngày ghi nhận và nguồn)',
    duplicateSnapshots, (group) => `${label(group[0].hotel_id)} "${group[0].room_type}" ${toDateOnly(group[0].captured_at)} x${group.length} (id: ${group.map((row) => row.id).join(', ')})`);

  add('P04', SEVERITY.WARNING, 'room_price_snapshots', 'Loại phòng chưa xác định (trống hoặc "chưa rõ")',
    snapshots.filter((row) => isUnknownRoomType(row.room_type)), (row) => `#${row.id} ${label(row.hotel_id)} "${row.room_type ?? ''}"`);

  const pricesByHotel = groupBy(snapshots.filter((row) => Number(row.price) > 0), (row) => row.hotel_id);
  const priceOutliers = [];
  for (const rows of pricesByHotel.values()) {
    const hotelMedian = median(rows.map((row) => Number(row.price)));
    if (!hotelMedian || rows.length < 3) continue;
    for (const row of rows) {
      const ratio = Number(row.price) / hotelMedian;
      if (ratio > thresholds.priceOutlierRatio || ratio < 1 / thresholds.priceOutlierRatio) priceOutliers.push({ row, ratio, hotelMedian });
    }
  }
  add('P05', SEVERITY.WARNING, 'room_price_snapshots', `Giá ngoại lệ (lệch > ${thresholds.priceOutlierRatio} lần trung vị giá của chính khách sạn)`,
    priceOutliers, ({ row, ratio, hotelMedian }) => `#${row.id} ${label(row.hotel_id)} price=${Number(row.price).toLocaleString('vi-VN')} (x${round(ratio)} so với trung vị ${Math.round(hotelMedian).toLocaleString('vi-VN')})`);

  add('P06', SEVERITY.WARNING, 'room_price_snapshots', 'Thời điểm ghi nhận giá nằm ở tương lai',
    snapshots.filter((row) => toDateOnly(row.captured_at) && toDateOnly(row.captured_at) > today),
    (row) => `#${row.id} ${label(row.hotel_id)} captured_at=${row.captured_at}`);

  add('P07', SEVERITY.WARNING, 'room_price_snapshots', 'Ngày lưu trú sớm hơn ngày ghi nhận giá',
    snapshots.filter((row) => row.stay_date && toDateOnly(row.captured_at) && row.stay_date < toDateOnly(row.captured_at)),
    (row) => `#${row.id} ${label(row.hotel_id)} stay_date=${row.stay_date} captured=${toDateOnly(row.captured_at)}`);

  add('P08', SEVERITY.WARNING, 'room_price_snapshots', 'Đơn vị tiền tệ không phải mã ISO 3 ký tự hoặc khác VND',
    snapshots.filter((row) => normalizeText(row.currency || 'VND') !== 'VND'), (row) => `#${row.id} currency=${row.currency}`);

  add('P09', SEVERITY.INFO, 'room_price_snapshots', 'Snapshot thiếu ngày lưu trú (stay_date)',
    snapshots.filter((row) => !row.stay_date), (row) => `#${row.id} ${label(row.hotel_id)}`);

  add('P10', SEVERITY.INFO, 'room_price_snapshots', 'Snapshot là dữ liệu ước tính (source_name gắn nhãn "ƯỚC TÍNH")',
    snapshots.filter((row) => isEstimatedSource(row.source_name)), (row) => `#${row.id} ${normalizeText(row.source_name)}`);

  // ----------------------------------------------- hotel_monthly_performance
  add('K01', SEVERITY.ERROR, 'hotel_monthly_performance', 'Bản ghi vận hành tham chiếu khách sạn không tồn tại (mồ côi)',
    performance.filter((row) => !hotelsById.has(row.hotel_id)), (row) => `#${row.id} hotel_id=${row.hotel_id}`);

  add('K02', SEVERITY.ERROR, 'hotel_monthly_performance', 'Số phòng không hợp lệ (phòng bán > phòng khả dụng, âm hoặc bằng 0)',
    performance.filter((row) => !(Number(row.rooms_available) > 0) || Number(row.rooms_sold) < 0 || Number(row.rooms_sold) > Number(row.rooms_available) || Number(row.room_revenue) < 0),
    (row) => `#${row.id} ${label(row.hotel_id)} ${row.report_month} sold=${row.rooms_sold}/${row.rooms_available} revenue=${row.room_revenue}`);

  add('K03', SEVERITY.ERROR, 'hotel_monthly_performance', 'Tháng báo cáo không phải ngày 01',
    performance.filter((row) => !String(row.report_month || '').endsWith('-01')), (row) => `#${row.id} report_month=${row.report_month}`);

  const performanceGroups = groupBy(performance, (row) => `${row.hotel_id}|${monthKey(row.report_month)}`);
  add('K04', SEVERITY.ERROR, 'hotel_monthly_performance', 'Trùng kỳ báo cáo (cùng khách sạn, cùng tháng)',
    [...performanceGroups.values()].filter((group) => group.length > 1),
    (group) => `${label(group[0].hotel_id)} ${monthKey(group[0].report_month)} x${group.length}`);

  const monthGaps = [];
  for (const [hotelId, rows] of groupBy(performance, (row) => row.hotel_id)) {
    const months = [...new Set(rows.map((row) => monthKey(row.report_month)).filter(Boolean))].sort();
    if (months.length < 2) continue;
    const present = new Set(months);
    const missing = [];
    for (let key = months[0]; key !== months.at(-1); key = nextMonth(key)) if (!present.has(key)) missing.push(key);
    if (missing.length) monthGaps.push({ hotelId, missing });
  }
  add('K05', SEVERITY.WARNING, 'hotel_monthly_performance', 'Chuỗi tháng bị đứt quãng (thiếu tháng giữa kỳ)',
    monthGaps, ({ hotelId, missing }) => `${label(hotelId)} thiếu: ${missing.join(', ')}`);

  add('K06', SEVERITY.WARNING, 'hotel_monthly_performance', `Công suất phòng bất thường (< ${thresholds.occupancyPct.min}% hoặc > ${thresholds.occupancyPct.max}%)`,
    performance.filter((row) => {
      const occupancy = (Number(row.rooms_sold) / Number(row.rooms_available)) * 100;
      return Number.isFinite(occupancy) && (occupancy < thresholds.occupancyPct.min || occupancy > thresholds.occupancyPct.max);
    }),
    (row) => `#${row.id} ${label(row.hotel_id)} ${row.report_month} occupancy=${round((row.rooms_sold / row.rooms_available) * 100)}%`);

  const avgSnapshotByHotel = new Map([...pricesByHotel].map(([hotelId, rows]) => [hotelId, rows.reduce((sum, row) => sum + Number(row.price), 0) / rows.length]));
  const adrMismatches = performance
    .filter((row) => Number(row.rooms_sold) > 0 && avgSnapshotByHotel.has(row.hotel_id))
    .map((row) => ({ row, adr: Number(row.room_revenue) / Number(row.rooms_sold), avg: avgSnapshotByHotel.get(row.hotel_id) }))
    .filter(({ adr, avg }) => adr / avg < thresholds.adrToSnapshotRatio.min || adr / avg > thresholds.adrToSnapshotRatio.max);
  add('K07', SEVERITY.WARNING, 'hotel_monthly_performance', `ADR lệch mạnh so với giá snapshot trung bình (ngoài ${thresholds.adrToSnapshotRatio.min}-${thresholds.adrToSnapshotRatio.max} lần)`,
    adrMismatches, ({ row, adr, avg }) => `${label(row.hotel_id)} ${row.report_month} ADR=${Math.round(adr).toLocaleString('vi-VN')} / giá TB=${Math.round(avg).toLocaleString('vi-VN')}`);

  add('K08', SEVERITY.INFO, 'hotel_monthly_performance', 'Bản ghi vận hành là dữ liệu ước tính (source_name gắn nhãn "ƯỚC TÍNH")',
    performance.filter((row) => isEstimatedSource(row.source_name)), (row) => `#${row.id} ${label(row.hotel_id)} ${row.report_month}`);

  const sorted = issues.sort((a, b) => SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity] || a.code.localeCompare(b.code));
  const failing = sorted.filter((issue) => issue.count > 0);
  return {
    generatedAt: now.toISOString(),
    totals: { hotels: hotels.length, snapshots: snapshots.length, performance: performance.length },
    summary: {
      checks: sorted.length,
      passed: sorted.length - failing.length,
      errors: failing.filter((issue) => issue.severity === SEVERITY.ERROR).length,
      warnings: failing.filter((issue) => issue.severity === SEVERITY.WARNING).length,
      infos: failing.filter((issue) => issue.severity === SEVERITY.INFO).length,
    },
    issues: sorted,
  };
}

/**
 * Hồ sơ dữ liệu (data profiling) phục vụ báo cáo quản lý dữ liệu.
 */
export function profileData({ hotels = [], snapshots = [], performance = [] }) {
  const hotelsById = new Map(hotels.map((hotel) => [hotel.id, hotel]));

  const byCity = [...groupBy(hotels, (hotel) => normalizeText(hotel.city) || '(trống)')]
    .map(([city, rows]) => {
      const ids = new Set(rows.map((hotel) => hotel.id));
      const prices = snapshots.filter((row) => ids.has(row.hotel_id)).map((row) => Number(row.price));
      return {
        city,
        hotels: rows.length,
        snapshots: prices.length,
        avgPrice: prices.length ? Math.round(prices.reduce((sum, value) => sum + value, 0) / prices.length) : null,
        medianPrice: prices.length ? Math.round(median(prices)) : null,
      };
    })
    .sort((a, b) => b.hotels - a.hotels || a.city.localeCompare(b.city, 'vi'));

  const byStars = [...groupBy(hotels, (hotel) => hotel.stars ?? 'không rõ')]
    .map(([stars, rows]) => ({ stars, hotels: rows.length }))
    .sort((a, b) => String(b.stars).localeCompare(String(a.stars)));

  const sourceBreakdown = (rows) => {
    const estimated = rows.filter((row) => isEstimatedSource(row.source_name)).length;
    return { total: rows.length, estimated, observed: rows.length - estimated, estimatedPct: rows.length ? round((estimated / rows.length) * 100, 1) : 0 };
  };

  const months = [...new Set(performance.map((row) => monthKey(row.report_month)).filter(Boolean))].sort();
  const totals = performance.reduce((acc, row) => ({
    available: acc.available + Number(row.rooms_available || 0),
    sold: acc.sold + Number(row.rooms_sold || 0),
    revenue: acc.revenue + Number(row.room_revenue || 0),
  }), { available: 0, sold: 0, revenue: 0 });

  const capturedDates = snapshots.map((row) => toDateOnly(row.captured_at)).filter(Boolean).sort();
  const topHotelsBySnapshots = [...groupBy(snapshots, (row) => row.hotel_id)]
    .map(([hotelId, rows]) => ({ hotel: hotelsById.get(hotelId)?.name ?? `hotel_id=${hotelId}`, snapshots: rows.length }))
    .sort((a, b) => b.snapshots - a.snapshots)
    .slice(0, 5);

  return {
    hotels: {
      total: hotels.length,
      cities: byCity.length,
      withEstimatedFields: hotels.filter((hotel) => hotel.estimated_fields?.length).length,
      byCity,
      byStars,
    },
    snapshots: {
      ...sourceBreakdown(snapshots),
      roomTypes: new Set(snapshots.map((row) => normalizeKey(row.room_type))).size,
      capturedFrom: capturedDates[0] ?? null,
      capturedTo: capturedDates.at(-1) ?? null,
      medianPrice: snapshots.length ? Math.round(median(snapshots.map((row) => Number(row.price)))) : null,
      topHotelsBySnapshots,
    },
    performance: {
      ...sourceBreakdown(performance),
      monthFrom: months[0] ?? null,
      monthTo: months.at(-1) ?? null,
      months: months.length,
      occupancyPct: totals.available ? round((totals.sold / totals.available) * 100) : null,
      adr: totals.sold ? Math.round(totals.revenue / totals.sold) : null,
      revpar: totals.available ? Math.round(totals.revenue / totals.available) : null,
      revenue: totals.revenue,
    },
  };
}

/**
 * Kiểm tra trước (dry-run) tệp JSON giá phòng trước khi chạy `npm run ingest`.
 * Định dạng giống `ingest-prices.js`: mảng object có hotel_name, room_type, price, source_name.
 */
export function validateIngestRecords(records, { hotels = [], snapshots = [], now = new Date() } = {}) {
  if (!Array.isArray(records)) {
    return { valid: [], errors: [{ position: 0, messages: ['Tệp JSON phải là một mảng (array) các bản ghi giá phòng.'] }], warnings: [] };
  }

  const hotelIdsByName = new Map(hotels.map((hotel) => [normalizeKey(hotel.name), hotel.id]));
  const hotelNamesByFolded = new Map(hotels.map((hotel) => [foldDiacritics(hotel.name).replace(/[^a-z0-9]/g, ''), hotel.name]));
  const existingKeys = new Set(snapshots.map((row) => [row.hotel_id, normalizeKey(row.room_type), toDateOnly(row.captured_at), normalizeKey(row.source_name)].join('|')));
  const seenInFile = new Map();
  const today = now.toISOString().slice(0, 10);
  const valid = [];
  const errors = [];
  const warnings = [];

  records.forEach((record, index) => {
    const position = index + 1;
    const messages = [];
    const notes = [];
    const name = normalizeText(record?.hotel_name);
    const hotelId = hotelIdsByName.get(normalizeKey(name));
    const price = Number(record?.price);
    const roomType = normalizeText(record?.room_type);
    const sourceName = normalizeText(record?.source_name);
    const capturedDate = record?.captured_at ? toDateOnly(record.captured_at) : today;

    if (!name) messages.push('Thiếu hotel_name.');
    else if (!hotelId) {
      const suggestion = hotelNamesByFolded.get(foldDiacritics(name).replace(/[^a-z0-9]/g, ''));
      messages.push(`hotel_name "${name}" không có trong bảng hotels${suggestion ? ` (gợi ý: "${suggestion}")` : ''}.`);
    }
    if (!roomType) messages.push('Thiếu room_type.');
    else if (isUnknownRoomType(roomType)) notes.push('room_type chưa xác định rõ.');
    if (!Number.isFinite(price) || price <= 0) messages.push(`price "${record?.price}" phải là số dương.`);
    else if (price > THRESHOLDS.maxPriceVnd) messages.push(`price ${price} vượt ngưỡng ${THRESHOLDS.maxPriceVnd.toLocaleString('vi-VN')} VNĐ.`);
    if (!sourceName) messages.push('Thiếu source_name.');
    if (record?.currency && !/^[A-Z]{3}$/.test(record.currency)) messages.push(`currency "${record.currency}" phải là mã ISO 4217 (VD: VND).`);
    if (record?.captured_at && !capturedDate) messages.push(`captured_at "${record.captured_at}" không đúng định dạng thời gian.`);
    if (record?.stay_date && !/^\d{4}-\d{2}-\d{2}$/.test(record.stay_date)) messages.push(`stay_date "${record.stay_date}" phải có dạng YYYY-MM-DD.`);
    if (record?.stay_date && capturedDate && record.stay_date < capturedDate) notes.push('stay_date sớm hơn ngày ghi nhận giá.');
    if (capturedDate && capturedDate > today) notes.push('captured_at nằm ở tương lai.');

    if (hotelId && roomType && sourceName && capturedDate) {
      const key = [hotelId, normalizeKey(roomType), capturedDate, normalizeKey(sourceName)].join('|');
      if (existingKeys.has(key)) messages.push('Trùng với snapshot đã có trong CSDL (cùng khách sạn, loại phòng, ngày, nguồn).');
      if (seenInFile.has(key)) messages.push(`Trùng với bản ghi #${seenInFile.get(key)} trong cùng tệp.`);
      else seenInFile.set(key, position);
    }

    if (messages.length) errors.push({ position, hotel_name: name, messages });
    else valid.push({ position, hotel_id: hotelId, hotel_name: name, room_type: roomType, price, source_name: sourceName });
    if (notes.length) warnings.push({ position, hotel_name: name, messages: notes });
  });

  return { valid, errors, warnings };
}
