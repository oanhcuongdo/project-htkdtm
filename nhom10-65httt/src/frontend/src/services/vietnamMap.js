// Dữ liệu và phép chiếu cho bản đồ khách sạn Việt Nam.
// Người phụ trách: Trịnh Thị Vân. Module thuần JavaScript để kiểm thử bằng node --test.

// [kinh độ, vĩ độ] của các điểm đến trong danh mục khách sạn
export const CITY_COORDS = {
  'Hà Giang': [104.98, 22.82], 'Sa Pa': [103.84, 22.34], 'Hà Nội': [105.85, 21.03], 'Mai Châu': [105.09, 20.66],
  'Uông Bí': [106.77, 21.04], 'Hạ Long': [107.08, 20.95], 'Cát Bà': [107.05, 20.73], 'Ninh Bình': [105.97, 20.25],
  'Huế': [107.59, 16.46], 'Lăng Cô': [108.08, 16.23], 'Đà Nẵng': [108.22, 16.06], 'Hội An': [108.33, 15.88],
  'Quy Nhơn': [109.22, 13.77], 'Sông Cầu': [109.22, 13.46], 'Nha Trang': [109.19, 12.24], 'Cam Ranh': [109.16, 11.92],
  'Vĩnh Hy': [109.2, 11.72], 'Đà Lạt': [108.44, 11.94], 'TP. Hồ Chí Minh': [106.7, 10.78], 'Cần Thơ': [105.78, 10.03],
  'Phú Quốc': [103.97, 10.22],
};
// Tên hiện sẵn trên bản đồ cho các điểm đến chính; các điểm khác hiện tên khi rê chuột hoặc phóng to
export const LABEL_SIDE = {
  'Sa Pa': 'left', 'Hà Nội': 'left', 'Huế': 'left', 'Đà Nẵng': 'right', 'Hội An': 'right', 'Quy Nhơn': 'right',
  'Nha Trang': 'right', 'Đà Lạt': 'left', 'TP. Hồ Chí Minh': 'left', 'Cần Thơ': 'right', 'Phú Quốc': 'left',
};
export const ARCHIPELAGOS = [
  { name: 'Quần đảo Hoàng Sa', coords: [112.0, 16.5] },
  { name: 'Quần đảo Trường Sa', coords: [113.8, 9.6] },
];

export const MAP_WIDTH = 620;
export const MAP_HEIGHT = 740;
const SCALE = 46.5;
const ORIGIN = [101.7, 23.7];
const LON_RATIO = Math.cos((16 * Math.PI) / 180);

export function project([lon, lat]) {
  return [(lon - ORIGIN[0]) * SCALE * LON_RATIO + 8, (ORIGIN[1] - lat) * SCALE + 8];
}

export function outlinePath(rings) {
  return rings.map((ring) => `M${ring.map((point) => project(point).map((v) => v.toFixed(1)).join(',')).join('L')}Z`).join('');
}

const normalize = (value) => String(value || '').normalize('NFC').trim();
const isEstimated = (record) => /^ước tính/i.test(normalize(record.source));
const mean = (values) => (values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null);

function groupBy(list, key) {
  const groups = new Map();
  list.forEach((item) => {
    if (!groups.has(item[key])) groups.set(item[key], []);
    groups.get(item[key]).push(item);
  });
  return groups;
}

/**
 * Gom theo điểm đến. Giá của điểm đến = trung bình của giá trung bình từng khách sạn,
 * để khách sạn có nhiều bản ghi không lấn át khách sạn khác.
 */
export function buildCityStats(hotels, priceRecords, performanceRecords) {
  const prices = groupBy(priceRecords.filter((record) => record.price > 0 && (record.currency || 'VND') === 'VND'), 'hotelId');
  const performance = groupBy(performanceRecords, 'hotelId');
  const cities = new Map();
  hotels.forEach((hotel) => {
    const records = prices.get(hotel.id) || [];
    const months = performance.get(hotel.id) || [];
    const name = normalize(hotel.city) || 'Chưa rõ';
    if (!cities.has(name)) cities.set(name, []);
    cities.get(name).push({
      id: hotel.id,
      name: hotel.name,
      stars: hotel.stars || 0,
      price: mean(records.map((record) => record.price)),
      estimatedPrices: records.filter(isEstimated).length,
      realPrices: records.filter((record) => !isEstimated(record)).length,
      roomsSold: months.reduce((sum, month) => sum + (month.roomsSold || 0), 0),
      roomsAvailable: months.reduce((sum, month) => sum + (month.roomsAvailable || 0), 0),
    });
  });
  return [...cities].map(([name, list]) => {
    const sold = list.reduce((sum, hotel) => sum + hotel.roomsSold, 0);
    const available = list.reduce((sum, hotel) => sum + hotel.roomsAvailable, 0);
    return {
      name,
      coords: CITY_COORDS[name] || null,
      hotels: list.sort((a, b) => (b.price ?? 0) - (a.price ?? 0)),
      count: list.length,
      price: mean(list.map((hotel) => hotel.price).filter((price) => price !== null)),
      occupancy: available ? (sold / available) * 100 : null,
      estimatedPrices: list.reduce((sum, hotel) => sum + hotel.estimatedPrices, 0),
      realPrices: list.reduce((sum, hotel) => sum + hotel.realPrices, 0),
    };
  }).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, 'vi'));
}

/** Đặt vòng tròn lên bản đồ và đẩy các vòng quá gần nhau ra xa (vd Đà Nẵng - Hội An); ax, ay là vị trí thật. */
export function placeMarkers(cities, toPoint = project) {
  const markers = cities.filter((city) => city.coords).map((city) => {
    const [ax, ay] = toPoint(city.coords);
    return { city, ax, ay, x: ax, y: ay, r: 9 + Math.sqrt(city.count) * 2.6 };
  });
  for (let round = 0; round < 200; round += 1) {
    let moved = false;
    for (let i = 0; i < markers.length; i += 1) {
      for (let j = i + 1; j < markers.length; j += 1) {
        const a = markers[i];
        const b = markers[j];
        const dx = b.x - a.x;
        const dy = b.y - a.y || 0.01;
        const distance = Math.hypot(dx, dy);
        const overlap = a.r + b.r + 3 - distance;
        if (overlap > 0.1) {
          const ux = dx / distance;
          const uy = dy / distance;
          a.x -= (ux * overlap) / 2; a.y -= (uy * overlap) / 2;
          b.x += (ux * overlap) / 2; b.y += (uy * overlap) / 2;
          moved = true;
        }
      }
    }
    if (!moved) break;
  }
  return markers;
}

/** Chia giá trị thành tối đa 5 mức theo phân vị; trả về ngưỡng trên của từng mức. */
export function buildScale(values, steps = 5) {
  const sorted = values.filter((value) => Number.isFinite(value)).sort((a, b) => a - b);
  if (!sorted.length) return [];
  const limits = Array.from({ length: steps }, (_, i) => sorted[Math.ceil(((i + 1) * sorted.length) / steps) - 1] ?? sorted[0]);
  return [...new Set(limits)];
}

export function levelOf(value, limits) {
  if (!Number.isFinite(value)) return -1;
  const index = limits.findIndex((limit) => value <= limit);
  return index < 0 ? limits.length - 1 : index;
}

/** Link Google Maps theo tên khách sạn (Maps URLs chính thức, không cần API key). */
export function googleMapsLinks(hotelName, city) {
  const query = encodeURIComponent(`${hotelName}, ${city}, Việt Nam`);
  return {
    embed: `https://www.google.com/maps?q=${query}&hl=vi&z=15&output=embed`,
    open: `https://www.google.com/maps/search/?api=1&query=${query}`,
    directions: `https://www.google.com/maps/dir/?api=1&destination=${query}`,
  };
}
