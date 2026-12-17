// Ghép kết quả trích xuất (AI hoặc quy tắc) với ngữ cảnh người dùng chọn thành các dòng để kiểm tra và nạp.
// Người phụ trách: Trịnh Thị Vân – thu thập và tiền xử lý dữ liệu.
// Module thuần JavaScript để có thể kiểm thử bằng node --test.
import { buildHotelIndex, cleanText, matchHotel } from './priceImport.js';

/**
 * @param result  { hotel, rows, warnings } từ AI hoặc extractPricesFromText
 * @param context { hotel, channel, stayDate, url, observedDate }
 * @returns {{ rows: Array, warnings: string[] }}
 */
export function buildCaptureRows(result, context, hotels) {
  const index = buildHotelIndex(hotels);
  const chosen = cleanText(context.hotel);
  const onPage = cleanText(result.hotel);
  const detected = onPage ? matchHotel(onPage, index) : null;
  const warnings = [...(result.warnings || [])];
  const rowWarnings = [];
  let hotelName = chosen;

  if (chosen) {
    const chosenHotel = matchHotel(chosen, index).hotel;
    if (chosenHotel && detected?.hotel && detected.hotel.id !== chosenHotel.id) {
      rowWarnings.push(`Trang ghi khách sạn "${onPage}", khác khách sạn đang chọn`);
    }
  } else if (detected?.hotel) {
    hotelName = detected.hotel.name;
    warnings.push(`AI đọc được tên khách sạn trên trang: "${onPage}"`);
  } else if (detected?.suggestion) {
    hotelName = detected.suggestion.name;
    rowWarnings.push(`Trang ghi "${onPage}", tự khớp gần đúng với "${hotelName}". Hãy kiểm tra có đúng khách sạn không`);
  } else {
    hotelName = onPage;
    warnings.push(onPage
      ? `Khách sạn "${onPage}" chưa có trong danh mục. Hãy chọn khách sạn ở ô phía trên.`
      : 'Chưa xác định được khách sạn. Hãy chọn khách sạn ở ô phía trên.');
  }
  if (!context.stayDate) warnings.push('Chưa chọn ngày nhận phòng: giá sẽ được lưu không có ngày lưu trú. Hãy chọn ngày ở ô phía trên.');

  const rows = (result.rows || []).map((row, i) => ({
    rowNumber: i + 1,
    hotel: hotelName,
    roomType: row.roomType,
    price: row.price,
    taxFee: row.taxFee,
    currency: row.currency,
    stayDate: context.stayDate || '',
    observedDate: context.observedDate,
    source: context.channel,
    sourceUrl: cleanText(context.url),
    extraWarnings: [
      ...rowWarnings,
      ...(row.nights > 1 ? [`Giá gốc cho ${row.nights} đêm, đã quy về giá/đêm`] : []),
      ...(row.warnings || []),
    ],
    notes: [
      ...(row.cancellation ? [`Điều kiện hủy: ${row.cancellation}`] : []),
      ...(row.breakfast ? ['Gồm bữa sáng'] : []),
    ],
  }));
  return { rows, warnings };
}
