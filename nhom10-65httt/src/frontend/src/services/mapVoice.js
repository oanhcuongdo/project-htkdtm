// Hiểu câu lệnh (nói hoặc gõ) cho trang bản đồ và soạn câu trả lời.
// Người phụ trách: Trịnh Thị Vân. Module thuần JavaScript để kiểm thử bằng node --test.
import { CITY_COORDS } from './vietnamMap.js';

/** Bỏ dấu, chữ thường, bỏ dấu câu: "Đà Nẵng!" -> "da nang" */
export function plain(text) {
  return String(text || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd')
    .toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
}

const ALIASES = {
  'TP. Hồ Chí Minh': ['ho chi minh', 'sai gon', 'tphcm', 'tp hcm', 'hcm'],
  'Sa Pa': ['sapa', 'sa pa'],
  'Vĩnh Hy': ['vinh hy', 'vinh hi'],
  'Lăng Cô': ['lang co'],
};
const CITY_PHRASES = Object.keys(CITY_COORDS)
  .flatMap((name) => [...new Set([plain(name), ...(ALIASES[name] || [])])].map((phrase) => ({ name, phrase })))
  .sort((a, b) => b.phrase.length - a.phrase.length);
const STAR_WORDS = { mot: 1, hai: 2, ba: 3, bon: 4, nam: 5 };

/** Câu nói -> { type, ... }; type 'unknown' nếu không hiểu. */
export function parseCommand(text) {
  const spoken = String(text || '').normalize('NFC').toLowerCase();
  const words = ` ${plain(text)} `;
  const has = (...phrases) => phrases.some((phrase) => words.includes(` ${phrase} `));
  if (!words.trim()) return { type: 'unknown' };

  // "dừng" bỏ dấu sẽ trùng "dùng", "đúng" nên phải so cả dấu
  if (/(?<!\p{L})(dừng|ngừng)(?!\p{L})/u.test(spoken) || has('stop')) return { type: 'stop' };
  const city = CITY_PHRASES.find(({ phrase }) => has(phrase));
  if (city) return { type: 'city', name: city.name };
  if (has('nhieu khach san nhat')) return { type: 'top', metric: 'count', order: 'max' };
  if (has('dat nhat', 'cao nhat', 'mac nhat')) return { type: 'top', metric: 'price', order: 'max' };
  if (has('re nhat', 'thap nhat')) return { type: 'top', metric: 'price', order: 'min' };
  const stars = words.match(/ ([1-5]|mot|hai|ba|bon|nam) sao /);
  if (stars) return { type: 'stars', value: STAR_WORDS[stars[1]] || Number(stars[1]) };
  if (has('trinh chieu', 'gioi thieu')) return { type: 'tour' };
  if (has('ve tinh')) return { type: 'view', value: 'satellite' };
  if (has('gian luoc')) return { type: 'view', value: 'simple' };
  if (has('tat ca', 'toan canh', 'ca nuoc', 'viet nam', 'quay lai')) return { type: 'all' };
  if (has('ban do')) return { type: 'view', value: 'street' };
  return { type: 'unknown' };
}

const millions = (value) => (value / 1e6).toLocaleString('vi-VN', { maximumFractionDigits: 1 });

export function describeCity(city) {
  const parts = [`${city.name} có ${city.count} khách sạn`];
  if (Number.isFinite(city.price)) parts.push(`giá trung bình khoảng ${millions(city.price)} triệu đồng một đêm`);
  const note = city.estimatedPrices > city.realPrices ? ' Phần lớn là giá ước tính.' : '';
  return `${parts.join(', ')}.${note}`;
}

/** Tìm điểm đến ứng với lệnh và soạn câu trả lời. cities: kết quả buildCityStats. */
export function resolveCommand(command, cities) {
  switch (command.type) {
    case 'city': {
      const city = cities.find((item) => item.name === command.name);
      return city
        ? { ...command, reply: describeCity(city) }
        : { type: 'none', reply: `Không có khách sạn nào ở ${command.name} với bộ lọc hiện tại.` };
    }
    case 'top': {
      const ranked = cities.filter((item) => Number.isFinite(item[command.metric]))
        .sort((a, b) => (command.order === 'max' ? b[command.metric] - a[command.metric] : a[command.metric] - b[command.metric]));
      if (!ranked.length) return { type: 'none', reply: 'Chưa có dữ liệu để so sánh.' };
      const label = command.metric === 'count' ? 'nhiều khách sạn nhất' : command.order === 'max' ? 'giá cao nhất' : 'giá thấp nhất';
      return { type: 'city', name: ranked[0].name, reply: `Trong hệ thống, nơi có ${label} là ${ranked[0].name}. ${describeCity(ranked[0])}` };
    }
    case 'stars': return { ...command, reply: `Đang lọc khách sạn ${command.value} sao.` };
    case 'tour': return { ...command, reply: 'Bắt đầu trình chiếu các điểm đến nổi bật.' };
    case 'stop': return { ...command, reply: 'Đã dừng.' };
    case 'view': return { ...command, reply: { satellite: 'Đã chuyển sang ảnh vệ tinh.', simple: 'Đã chuyển sang bản đồ giản lược.', street: 'Đã chuyển sang bản đồ đường phố.' }[command.value] };
    case 'all': {
      const total = cities.reduce((sum, city) => sum + city.count, 0);
      return { ...command, reply: `Toàn cảnh: ${total} khách sạn tại ${cities.length} điểm đến.` };
    }
    default: return { type: 'unknown', reply: 'Mình chưa hiểu. Hãy thử nói tên điểm đến, ví dụ "Đà Nẵng", hoặc "nơi đắt nhất".' };
  }
}
