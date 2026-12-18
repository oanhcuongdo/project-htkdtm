// Phương pháp đối chứng KHÔNG dùng AI: trích giá phòng từ văn bản sao chép trang đặt phòng
// bằng quy tắc (biểu thức chính quy + máy trạng thái theo dòng).
// Dùng để so sánh với Gemini trong data_collection/evaluation.
// Người phụ trách: Trịnh Thị Vân – thu thập và tiền xử lý dữ liệu.

const CURRENCY = String.raw`(?:VND|VNĐ|₫|đ|USD|US\$|\$)`;
const AMOUNT = String.raw`\d{1,3}(?:[.,\s]\d{3})+|\d{4,}`;
const PRICE_RE = new RegExp(String.raw`(?:${CURRENCY}\s*(${AMOUNT})|(${AMOUNT})\s*${CURRENCY})`, 'i');
// Không dùng \b vì \b của JavaScript không hiểu chữ có dấu (vd "thự" ở cuối "biệt thự")
const ROOM_RE = /(?<!\p{L})(phòng|room|suite|villa|biệt thự|studio|deluxe|superior|standard|executive|premium|family|twin|double|king|queen|bungalow|nhà gỗ|apartment|căn hộ|penthouse)(?!\p{L})/iu;
const TAX_RE = /(thuế|phí|tax|fee|charges)/i;
const TAX_INCLUDED_RE = /(đã bao gồm|bao gồm thuế|includes? taxes|taxes and fees included|incl\.? taxes)/i;
const CANCEL_RE = /(hủy|huỷ|hoàn tiền|cancel|refund)/i;
const NIGHTS_RE = /(\d+)\s*(đêm|night)/i;
// Giá dịch vụ thêm ("Bữa sáng VND 250.000"), không phải giá phòng
const ADDON_RE = /(bữa (?:sáng|trưa|tối)|ăn sáng|breakfast|lunch|dinner)/i;
const INCLUDED_RE = /(bao gồm|gồm|included|includes|with)/i;
// Nhãn giá gạch ngang; nhãn giá không kèm số thì không ngắt chuỗi "giá gốc -> giá sau giảm"
const ORIGINAL_RE = /(giá gốc|giá ban đầu|giá cũ|giá trước đây|original price|was )/i;
const CURRENT_RE = /(giá hiện tại|giá mới|current price|now )/i;
const PRICE_LABEL_RE = /^(giá|price|original|current|was|now)(?!\p{L})/iu;
// Tiện nghi có chữ "phòng" nhưng không phải tên phòng; chữ đơn lẻ ("Phòng", "Suite") thường là nhãn loại chỗ ở
const FACILITY_RE = /(còn (?:lại )?\d+ (?:phòng|căn)|\d+ rooms? left|phòng (?:tắm|vệ sinh|khách chung|không hút thuốc|gym|xông hơi)|dịch vụ phòng|bathroom|room service|non-smoking|^loại (?:phòng|chỗ))/i;
const BARE_TYPE_RE = /^(?:phòng|room|suite|villa|biệt thự|studio|bungalow|apartment|căn hộ)$/i;
const NOISE_RE = /(m²|m2|khách|guest|người lớn|adult|wifi|đánh giá|review|chỉ còn|only \d|left)/i;

function amountToNumber(text) {
  return Number(String(text).replace(/[^\d]/g, ''));
}

function currencyOf(line) {
  return /USD|US\$|\$/.test(line) ? 'USD' : 'VND';
}

/** Lấy giá cuối cùng trên dòng (giá sau giảm thường đứng sau giá gạch ngang). */
function lastPrice(line) {
  const re = new RegExp(PRICE_RE.source, 'gi');
  let match;
  let value = null;
  while ((match = re.exec(line))) value = amountToNumber(match[1] || match[2]);
  return value;
}

/**
 * @returns {{ rows: Array<{roomType, price, taxFee, currency, nights, cancellation}>, warnings: string[] }}
 */
export function extractPricesFromText(text) {
  const lines = String(text ?? '')
    .split(/\r?\n/)
    .map((line) => line.replace(/\s+/g, ' ').trim())
    .filter(Boolean);
  const rows = [];
  let room = '';
  let nights = 1;
  let current = null;
  let waitingForPrice = false; // đã có tên phòng nhưng chưa gặp giá nào
  let justPriced = false; // dòng ngay trước là giá -> giá thấp hơn ở dòng này là giá sau giảm

  const flush = () => {
    if (current && current.price) rows.push(current);
    current = null;
  };

  lines.forEach((line) => {
    const afterPrice = justPriced;
    justPriced = false;
    const nightsMatch = line.match(NIGHTS_RE);
    if (nightsMatch && !PRICE_RE.test(line)) nights = Math.max(1, Number(nightsMatch[1]));

    const isTax = TAX_RE.test(line) && /^\+|\+\s*(VND|₫|\d)/i.test(line);
    if (isTax && current) {
      current.taxFee = Math.round((lastPrice(line) || 0) / current.nights); // thuế/phí của cả kỳ -> mỗi đêm
      return;
    }
    if (TAX_INCLUDED_RE.test(line) && current) {
      current.taxFee = 0;
      return;
    }
    if (CANCEL_RE.test(line) && !PRICE_RE.test(line)) {
      if (current) current.cancellation = line.slice(0, 200);
      return;
    }
    if (PRICE_RE.test(line) && !isTax) {
      if (ADDON_RE.test(line) && !INCLUDED_RE.test(line)) return;
      if (ORIGINAL_RE.test(line) && !CURRENT_RE.test(line)) { justPriced = afterPrice; return; }
      const price = lastPrice(line);
      if (!price || !room) return;
      justPriced = true;
      waitingForPrice = false;
      if (afterPrice && current && Math.round(price / current.nights) <= current.price) {
        current.price = Math.round(price / current.nights); // giá gạch ngang ở dòng trên, giá sau giảm ở dòng này
        return;
      }
      // Giá mới cho cùng loại phòng = lựa chọn giá khác (vd không hoàn tiền / có bữa sáng)
      flush();
      const lineNights = line.match(NIGHTS_RE);
      const n = lineNights ? Math.max(1, Number(lineNights[1])) : nights;
      current = { roomType: room, price: Math.round(price / n), taxFee: 0, currency: currencyOf(line), nights: n, cancellation: '' };
      return;
    }
    if (afterPrice && PRICE_LABEL_RE.test(line)) { justPriced = true; return; }
    const isLabel = FACILITY_RE.test(line) || (waitingForPrice && BARE_TYPE_RE.test(line));
    if (ROOM_RE.test(line) && !isLabel && !NOISE_RE.test(line) && line.length <= 90 && !/^\d/.test(line)) {
      flush();
      room = line.normalize('NFC'); // chữ sao chép từ web có thể ở dạng dấu tách rời
      waitingForPrice = true;
    }
  });
  flush();

  const warnings = rows.length ? [] : ['Không tìm thấy cặp "tên phòng – giá" nào trong văn bản.'];
  return { rows, warnings };
}
