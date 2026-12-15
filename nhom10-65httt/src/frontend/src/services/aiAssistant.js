/**
 * Service gửi yêu cầu phân tích tới Gemini proxy phía backend.
 */
import { supabase } from './supabase';

export async function analyzeHotelPerformance(metrics = [], question = '') {
  if (!supabase) {
    throw new Error('Supabase chưa được cấu hình; cần đăng nhập để sử dụng AI.');
  }
  const { data, error: sessionError } = await supabase.auth.getSession();
  if (sessionError) throw sessionError;
  const accessToken = data.session?.access_token;
  if (!accessToken) throw new Error('Vui lòng đăng nhập để sử dụng AI.');

  const response = await fetch('/api/ai/analyze', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ metrics: metrics.slice(0, 15), question }),
  });

  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error('Gemini proxy trả về phản hồi không hợp lệ.');
  }
  if (!response.ok) throw new Error(result?.error || `Lỗi AI proxy (HTTP ${response.status}).`);
  if (typeof result?.reply !== 'string' || !result.reply.trim()) {
    throw new Error('AI không trả về nội dung phân tích.');
  }
  return result.reply.trim();
}