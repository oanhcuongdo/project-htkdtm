// Trích xuất giá phòng từ ảnh chụp màn hình hoặc văn bản bằng Gemini (AI đa phương thức).
// Người phụ trách: Trịnh Thị Vân – thu thập và tiền xử lý dữ liệu.
//
// Module thuần: chỉ dựng yêu cầu gửi Gemini và đọc kết quả, không gọi mạng,
// để dùng chung cho ai-server.js và script đánh giá (data_collection/evaluation).

export const MAX_IMAGE_BYTES = 4 * 1024 * 1024; // 4 MB ảnh gốc
export const MAX_TEXT_LENGTH = 20000;
export const MAX_ROWS = 60;
export const ALLOWED_IMAGE_TYPES = ['image/png', 'image/jpeg', 'image/webp'];

export class ExtractionInputError extends Error {}

/** JSON Schema bắt Gemini trả về đúng cấu trúc (structured output). */
export const EXTRACTION_SCHEMA = {
  type: 'OBJECT',
  properties: {
    hotel: { type: 'STRING', description: 'Tên khách sạn hiển thị trên trang, rỗng nếu không thấy' },
    rows: {
      type: 'ARRAY',
      items: {
        type: 'OBJECT',
        properties: {
          roomType: { type: 'STRING', description: 'Tên loại phòng đúng như trên trang' },
          price: { type: 'NUMBER', description: 'Giá cho toàn bộ kỳ lưu trú đang hiển thị, đơn vị theo currency, chưa cộng thuế/phí nếu trang tách riêng' },
          taxFee: { type: 'NUMBER', description: 'Thuế/phí cộng thêm; 0 nếu đã gồm hoặc không hiển thị' },
          currency: { type: 'STRING', description: 'Mã tiền tệ ISO, ví dụ VND, USD' },
          nights: { type: 'NUMBER', description: 'Số đêm mà giá áp dụng; 1 nếu là giá/đêm hoặc không rõ' },
          cancellation: { type: 'STRING', description: 'Điều kiện hủy, rỗng nếu không thấy' },
          breakfast: { type: 'BOOLEAN', description: 'Có bao gồm bữa sáng' },
          confidence: { type: 'NUMBER', description: 'Mức tự tin 0..1 cho dòng này' },
        },
        required: ['roomType', 'price'],
      },
    },
    warnings: { type: 'ARRAY', items: { type: 'STRING' } },
  },
  required: ['rows'],
};

function clean(value, max = 200) {
  return typeof value === 'string' ? value.replace(/\s+/g, ' ').trim().slice(0, max) : '';
}

/** Kiểm tra đầu vào: một ảnh (base64) hoặc một đoạn văn bản. */
export function validateExtractionInput(body = {}) {
  const hasImage = typeof body.image === 'string' && body.image.length > 0;
  const hasText = typeof body.text === 'string' && body.text.trim().length > 0;
  if (hasImage === hasText) throw new ExtractionInputError('Cần gửi đúng một trong hai: ảnh chụp màn hình hoặc văn bản.');

  if (hasImage) {
    if (!ALLOWED_IMAGE_TYPES.includes(body.mimeType)) {
      throw new ExtractionInputError('Ảnh phải là PNG, JPEG hoặc WEBP.');
    }
    if (!/^[A-Za-z0-9+/=]+$/.test(body.image)) throw new ExtractionInputError('Dữ liệu ảnh không hợp lệ.');
    const bytes = Math.floor((body.image.length * 3) / 4);
    if (bytes > MAX_IMAGE_BYTES) throw new ExtractionInputError('Ảnh vượt quá 4 MB. Hãy cắt ảnh chỉ còn bảng giá phòng.');
  }
  if (hasText && body.text.length > MAX_TEXT_LENGTH) {
    throw new ExtractionInputError(`Văn bản vượt quá ${MAX_TEXT_LENGTH.toLocaleString('vi-VN')} ký tự.`);
  }
  return {
    kind: hasImage ? 'image' : 'text',
    image: hasImage ? body.image : null,
    mimeType: hasImage ? body.mimeType : null,
    text: hasText ? body.text : null,
    hint: {
      hotel: clean(body.hotel, 200),
      channel: clean(body.channel, 60),
      stayDate: clean(body.stayDate, 20),
    },
  };
}

export function buildExtractionPrompt(hint = {}) {
  const context = [
    hint.hotel && `Khách sạn đang xem (do người dùng chọn): ${hint.hotel}`,
    hint.channel && `Kênh đặt phòng: ${hint.channel}`,
    hint.stayDate && `Ngày nhận phòng: ${hint.stayDate}`,
  ].filter(Boolean).join('\n');
  return [
    'Bạn là công cụ trích xuất dữ liệu có cấu trúc. Đầu vào là ảnh chụp màn hình hoặc văn bản sao chép từ trang đặt phòng khách sạn (Booking, Agoda, Traveloka, website khách sạn).',
    'Nhiệm vụ: liệt kê MỖI lựa chọn giá phòng đang hiển thị thành một dòng.',
    'Quy tắc:',
    '- Chỉ lấy thông tin nhìn thấy rõ trên đầu vào. Không suy đoán, không bịa giá. Không thấy thì bỏ qua dòng đó.',
    '- Cùng một loại phòng có nhiều lựa chọn giá (khác điều kiện hủy/bữa sáng) thì mỗi lựa chọn là một dòng.',
    '- price là số, không dấu phân cách hàng nghìn. "VND 2.500.000" hoặc "2,500,000 ₫" -> 2500000.',
    '- Nếu có giá gạch ngang (giá gốc) và giá sau giảm, lấy giá sau giảm.',
    '- Nếu trang ghi "+ VND 300.000 thuế và phí" thì taxFee = 300000; nếu ghi "đã bao gồm thuế và phí" thì taxFee = 0.',
    '- Nếu giá hiển thị cho nhiều đêm (ví dụ "2 đêm, 2 người lớn") thì ghi nights tương ứng.',
    '- Bỏ qua quảng cáo, khách sạn khác được gợi ý, và giá của các ngày khác.',
    '- Ghi vào warnings mọi chỗ không chắc chắn (chữ mờ, bị cắt, đơn vị lạ).',
    context && `Ngữ cảnh:\n${context}`,
  ].filter(Boolean).join('\n');
}

/** Thân yêu cầu gửi Gemini generateContent: chế độ JSON có schema, nhiệt độ 0. */
export function buildExtractionRequest(input) {
  const parts = [{ text: buildExtractionPrompt(input.hint) }];
  if (input.kind === 'image') parts.push({ inlineData: { mimeType: input.mimeType, data: input.image } });
  else parts.push({ text: `VĂN BẢN TRANG:\n"""\n${input.text}\n"""` });
  return {
    contents: [{ role: 'user', parts }],
    generationConfig: {
      temperature: 0,
      maxOutputTokens: 16384, // gồm cả token suy nghĩ của mô hình
      responseMimeType: 'application/json',
      responseSchema: EXTRACTION_SCHEMA,
    },
  };
}

function toNumber(value) {
  if (typeof value === 'number') return Number.isFinite(value) ? value : null;
  if (typeof value === 'string') {
    const digits = value.replace(/[^\d]/g, '');
    return digits ? Number(digits) : null;
  }
  return null;
}

/**
 * Đọc phản hồi Gemini -> danh sách dòng chuẩn hóa.
 * Giá nhiều đêm được quy về giá/đêm để khớp với room_price_snapshots.
 */
export function parseExtractionResponse(geminiJson) {
  const candidate = geminiJson?.candidates?.[0];
  const text = (candidate?.content?.parts || []).filter((part) => !part.thought).map((part) => part.text || '').join('');
  if (!text.trim()) {
    throw new Error(candidate?.finishReason === 'MAX_TOKENS'
      ? 'AI hết giới hạn độ dài trước khi trả kết quả. Hãy cắt ảnh nhỏ hơn (chỉ bảng giá).'
      : 'AI không trả về dữ liệu.');
  }
  let data;
  try {
    data = JSON.parse(text.replace(/^```(?:json)?\s*|\s*```$/g, ''));
  } catch {
    throw new Error('AI trả về dữ liệu không đúng định dạng JSON.');
  }
  const warnings = Array.isArray(data.warnings) ? data.warnings.map((w) => clean(w, 300)).filter(Boolean).slice(0, 10) : [];
  const rows = (Array.isArray(data.rows) ? data.rows : []).slice(0, MAX_ROWS).map((row) => {
    const nights = Math.max(1, Math.round(toNumber(row.nights) || 1));
    const price = toNumber(row.price);
    const taxFee = toNumber(row.taxFee) || 0;
    const rowWarnings = [];
    if (nights > 1) rowWarnings.push(`Giá gốc cho ${nights} đêm, đã quy về giá/đêm`);
    const confidence = typeof row.confidence === 'number' ? Math.max(0, Math.min(1, row.confidence)) : null;
    if (confidence !== null && confidence < 0.6) rowWarnings.push(`AI không chắc chắn (độ tin cậy ${Math.round(confidence * 100)}%)`);
    return {
      roomType: clean(row.roomType, 120),
      price: price === null ? null : Math.round(price / nights),
      taxFee: Math.round(taxFee / nights),
      currency: (clean(row.currency, 3) || 'VND').toUpperCase(),
      cancellation: clean(row.cancellation, 200),
      breakfast: row.breakfast === true,
      confidence,
      warnings: rowWarnings,
    };
  }).filter((row) => row.roomType || row.price !== null);
  return { hotel: clean(data.hotel, 200), rows, warnings };
}
