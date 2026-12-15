// Gọi backend /api/ai/extract để Gemini trích giá phòng từ ảnh chụp màn hình hoặc văn bản.
// Người phụ trách: Trịnh Thị Vân – thu thập và tiền xử lý dữ liệu.
import { supabase } from './supabase';

export const MAX_UPLOAD_BYTES = 4 * 1024 * 1024;
const MAX_DIMENSION = 2000;

function readAsDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error('Không đọc được ảnh.'));
    reader.readAsDataURL(blob);
  });
}

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error('File không phải ảnh hợp lệ.'));
    image.src = src;
  });
}

/**
 * Ảnh -> { base64, mimeType, preview }. Ảnh quá lớn được thu nhỏ (cạnh dài tối đa 2000px, JPEG)
 * để vừa giới hạn 4 MB của backend mà chữ vẫn đủ rõ cho AI đọc.
 */
export async function prepareImage(file) {
  if (!/^image\/(png|jpeg|webp)$/.test(file.type)) throw new Error('Chỉ nhận ảnh PNG, JPEG hoặc WEBP.');
  let dataUrl = await readAsDataUrl(file);
  const image = await loadImage(dataUrl);
  const scale = Math.min(1, MAX_DIMENSION / Math.max(image.width, image.height));
  if (file.size > MAX_UPLOAD_BYTES || scale < 1) {
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(image.width * scale);
    canvas.height = Math.round(image.height * scale);
    canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
    dataUrl = canvas.toDataURL('image/jpeg', 0.88);
  }
  const [header, base64] = dataUrl.split(',');
  const mimeType = header.match(/data:(.*?);/)[1];
  if ((base64.length * 3) / 4 > MAX_UPLOAD_BYTES) throw new Error('Ảnh vẫn quá lớn sau khi nén. Hãy cắt ảnh chỉ còn bảng giá.');
  return { base64, mimeType, preview: dataUrl, width: image.width, height: image.height };
}

/** @returns {Promise<{hotel: string, rows: Array, warnings: string[]}>} */
export async function requestAiExtraction({ image, mimeType, text, hotel, channel, stayDate }) {
  if (!supabase) throw new Error('Supabase chưa được cấu hình; cần đăng nhập để dùng AI.');
  const { data, error } = await supabase.auth.getSession();
  if (error) throw error;
  const accessToken = data.session?.access_token;
  if (!accessToken) throw new Error('Vui lòng đăng nhập để dùng AI.');

  let response;
  try {
    response = await fetch('/api/ai/extract', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${accessToken}` },
      body: JSON.stringify(image ? { image, mimeType, hotel, channel, stayDate } : { text, hotel, channel, stayDate }),
    });
  } catch {
    throw new Error('Không kết nối được backend AI. Hãy chạy "npm run ai:server" trong src/backend.');
  }
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error(response.status === 404 || response.status === 502 || response.status === 504
      ? 'Không kết nối được backend AI. Hãy chạy "npm run ai:server" trong src/backend.'
      : 'Backend AI trả về phản hồi không hợp lệ.');
  }
  if (!response.ok) throw new Error(result?.error || `Lỗi AI (HTTP ${response.status}).`);
  return { hotel: result.hotel || '', rows: Array.isArray(result.rows) ? result.rows : [], warnings: result.warnings || [] };
}
