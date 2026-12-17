import { createServer } from 'node:http';
import {
  ExtractionInputError,
  buildExtractionRequest,
  parseExtractionResponse,
  validateExtractionInput,
} from './modules/price-extraction.js';

export const GEMINI_MODEL = 'gemini-4-hydrogen';
export const GEMINI_FALLBACK_MODELS = ['gemini-3.5-flash-lite'];
const GEMINI_RETRYABLE_STATUSES = new Set([404, 429, 500, 502, 503, 504]);
const buildGeminiEndpoint = (model) =>
  `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`;
const MAX_BODY_BYTES = 64 * 1024;
const MAX_EXTRACT_BODY_BYTES = 6 * 1024 * 1024; // ảnh chụp màn hình dạng base64
const ANALYZE_PATH = '/api/ai/analyze';
const EXTRACT_PATH = '/api/ai/extract';
const MAX_METRICS = 15;
const MAX_QUESTION_LENGTH = 1000;
const RATE_LIMIT_WINDOW_MS = 5 * 60 * 1000;
const RATE_LIMIT_REQUESTS = 10;
const OVERLOAD_RETRY_DELAYS_MS = [2000, 5000]; // Gemini quá tải (503) hoặc rớt mạng: chờ rồi thử lại

class HttpError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function sendJson(response, status, payload) {
  response.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  response.end(JSON.stringify(payload));
}

async function readJsonBody(request, maxBytes = MAX_BODY_BYTES) {
  if (!request.headers['content-type']?.toLowerCase().startsWith('application/json')) {
    throw new HttpError(415, 'Yêu cầu phải có Content-Type application/json.');
  }

  const chunks = [];
  let size = 0;
  for await (const chunk of request) {
    size += chunk.length;
    if (size > maxBytes) {
      throw new HttpError(413, 'Dữ liệu gửi lên vượt quá giới hạn cho phép.');
    }
    chunks.push(chunk);
  }

  try {
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
  } catch {
    throw new HttpError(400, 'Nội dung JSON không hợp lệ.');
  }
}

function safeString(value, maxLength) {
  return typeof value === 'string' ? value.slice(0, maxLength) : '';
}

function safeNumber(value) {
  const number = typeof value === 'number' || (typeof value === 'string' && value.trim())
    ? Number(value)
    : 0;
  return Number.isFinite(number) ? number : 0;
}

function buildPrompt(metrics, question, role) {
  const summaryPayload = metrics.map((item) => ({
    name: safeString(item.hotel || item.month || 'N/A', 120),
    city: safeString(item.city, 100),
    adr: safeNumber(item.adr || item.avgPrice),
    occupancy: safeNumber(item.occupancy),
    revpar: safeNumber(item.revpar),
    revenue: safeNumber(item.revenue),
  }));
  const isAdmin = role === 'admin';
  const userPrompt = question.trim()
    ? `Yêu cầu cụ thể của ${isAdmin ? 'quản trị viên' : 'người xem phân tích'}: ${question.trim()}`
    : isAdmin
      ? 'Tập trung vào kiểm soát dữ liệu, phát hiện ngoại lệ snapshot giá, khách sạn có công suất/RevPAR bất thường và đề xuất 3 ưu tiên vận hành.'
      : 'Tập trung vào quyết định tham khảo: khách sạn đáng quan tâm, cơ hội định giá, rủi ro công suất và 3 bước hành động ngắn hạn.';

  return [
    isAdmin
      ? 'Bạn là giám sát dữ liệu và vận hành doanh thu khách sạn cho cấp quản trị.'
      : 'Bạn là trợ lý tư vấn kinh doanh khách sạn cho người dùng xem báo cáo.',
    'Dữ liệu dưới đây được trích xuất từ hệ thống Hotel BI (đơn vị tiền tệ VNĐ). Chỉ kết luận trên dữ liệu cung cấp; không suy đoán dữ liệu thiếu.',
    JSON.stringify(summaryPayload),
    userPrompt,
    isAdmin
      ? 'Trả lời theo 4 mục ngắn: "Tín hiệu dữ liệu", "Khách sạn cần ưu tiên", "Rủi ro/vấn đề", "Hành động quản trị". Mỗi mục có tối đa 3 gạch đầu dòng.'
      : 'Trả lời theo 4 mục ngắn: "Điểm đáng chú ý", "Cơ hội", "Rủi ro", "Bước tiếp theo". Mỗi mục có tối đa 3 gạch đầu dòng; ưu tiên nội dung dễ hành động.',
  ].join('\n\n');
}

function validateMetrics(metrics) {
  if (!Array.isArray(metrics) || metrics.length === 0 || metrics.length > MAX_METRICS) {
    throw new HttpError(400, `Cần gửi từ 1 đến ${MAX_METRICS} dòng dữ liệu phân tích.`);
  }
  if (metrics.some((item) => !item || typeof item !== 'object' || Array.isArray(item))) {
    throw new HttpError(400, 'Dữ liệu phân tích không hợp lệ.');
  }
}

async function callGeminiWithFallback({
  fetchImpl,
  apiKey,
  geminiBody,
  models,
  retryDelays,
  geminiTimeoutMs,
}) {
  let lastError = null;

  for (let index = 0; index < models.length; index += 1) {
    const modelName = models[index];
    const hasFallback = index < models.length - 1;
    const timeoutMs = hasFallback && geminiTimeoutMs === 90_000 ? 30_000 : geminiTimeoutMs;
    const maxAttempts = hasFallback ? 1 : retryDelays.length + 1;

    let geminiResponse = null;
    let shouldTryNextModel = false;

    for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), timeoutMs);
      let networkError = null;

      try {
        geminiResponse = await fetchImpl(buildGeminiEndpoint(modelName), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'x-goog-api-key': apiKey,
          },
          body: JSON.stringify(geminiBody),
          signal: controller.signal,
        });
      } catch (error) {
        if (controller.signal.aborted) {
          console.error(`Gemini request timed out (${modelName}).`);
          lastError = new HttpError(
            504,
            `Gemini không trả lời trong ${Math.round(timeoutMs / 1000)} giây. Vui lòng thử lại, hoặc cắt ảnh chỉ còn bảng giá.`,
          );
          if (hasFallback) {
            shouldTryNextModel = true;
            break;
          }
          throw lastError;
        }
        networkError = error;
      } finally {
        clearTimeout(timeout);
      }

      const canRetry = attempt < maxAttempts - 1;
      if (networkError) {
        const code = networkError.cause?.code || networkError.code || networkError.name;
        console.error(`Gemini connection failed (${modelName}):`, code);
        lastError = new HttpError(
          502,
          `Không thể kết nối Gemini (${code}). Hãy kiểm tra mạng, VPN rồi thử lại.`,
        );
        if (canRetry) {
          await new Promise((resolve) => setTimeout(resolve, retryDelays[attempt]));
          continue;
        }
        if (hasFallback) {
          shouldTryNextModel = true;
          break;
        }
        throw lastError;
      }

      if (geminiResponse.status === 503) {
        console.error(`Gemini HTTP 503 (${modelName}): high demand`);
        lastError = new HttpError(
          503,
          'Máy chủ Gemini đang quá tải, đã tự thử lại nhưng chưa được. Vui lòng thử lại sau vài phút.',
        );
        if (canRetry) {
          await new Promise((resolve) => setTimeout(resolve, retryDelays[attempt]));
          continue;
        }
        if (hasFallback) {
          shouldTryNextModel = true;
          break;
        }
        throw lastError;
      }

      break;
    }

    if (shouldTryNextModel) continue;

    const responseText = await geminiResponse.text();
    let result;
    try {
      result = JSON.parse(responseText);
    } catch {
      result = null;
    }

    if (!geminiResponse.ok) {
      const errorMessage = result?.error?.message || `Gemini từ chối yêu cầu (HTTP ${geminiResponse.status}).`;
      console.error(`Gemini HTTP ${geminiResponse.status} (${modelName}):`, errorMessage);
      lastError = new HttpError(geminiResponse.status === 429 ? 429 : 502, errorMessage);
      if (hasFallback && GEMINI_RETRYABLE_STATUSES.has(geminiResponse.status)) {
        continue;
      }
      throw lastError;
    }

    return result;
  }

  throw lastError || new HttpError(502, 'Không thể kết nối Gemini. Vui lòng thử lại sau.');
}

export function createAiServer({
  apiKey,
  supabase,
  createSupabaseForToken,
  fetchImpl = fetch,
  now = Date.now,
  model = GEMINI_MODEL,
  fallbackModels = [],
  retryDelays = OVERLOAD_RETRY_DELAYS_MS,
  geminiTimeoutMs = 90_000,
}) {
  const modelCandidates = [...new Set([model, ...fallbackModels].filter(Boolean))];
  const userRequests = new Map();

  return createServer(async (request, response) => {
    try {
      const pathname = new URL(request.url, 'http://localhost').pathname;
      if (pathname !== ANALYZE_PATH && pathname !== EXTRACT_PATH) {
        sendJson(response, 404, { error: 'Không tìm thấy endpoint.' });
        return;
      }
      if (request.method !== 'POST') {
        response.setHeader('Allow', 'POST');
        sendJson(response, 405, { error: 'Phương thức không được hỗ trợ.' });
        return;
      }
      if (!apiKey) {
        throw new HttpError(503, 'Backend chưa cấu hình GEMINI_API_KEY trong tệp src/backend/.env.');
      }

      const isExtract = pathname === EXTRACT_PATH;
      const body = await readJsonBody(request, isExtract ? MAX_EXTRACT_BODY_BYTES : MAX_BODY_BYTES);
      let extractionInput = null;
      if (isExtract) {
        try {
          extractionInput = validateExtractionInput(body);
        } catch (error) {
          if (error instanceof ExtractionInputError) throw new HttpError(400, error.message);
          throw error;
        }
      } else {
        validateMetrics(body.metrics);
        if (typeof body.question !== 'undefined'
          && (typeof body.question !== 'string' || body.question.length > MAX_QUESTION_LENGTH)) {
          throw new HttpError(400, `Câu hỏi không được vượt quá ${MAX_QUESTION_LENGTH} ký tự.`);
        }
      }

      const authorization = request.headers.authorization || '';
      const tokenMatch = authorization.match(/^Bearer\s+(.+)$/i);
      if (!tokenMatch) {
        throw new HttpError(401, 'Vui lòng đăng nhập để sử dụng AI.');
      }

      const userSupabase = createSupabaseForToken
        ? createSupabaseForToken(tokenMatch[1])
        : supabase;
      const { data: authData, error: authError } = await userSupabase.auth.getUser(tokenMatch[1]);
      if (authError || !authData?.user) {
        throw new HttpError(401, 'Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.');
      }

      const currentTime = now();
      for (const [userId, usage] of userRequests) {
        if (currentTime - usage.startedAt >= RATE_LIMIT_WINDOW_MS) userRequests.delete(userId);
      }
      const usage = userRequests.get(authData.user.id);
      if (usage && currentTime - usage.startedAt < RATE_LIMIT_WINDOW_MS
        && usage.count >= RATE_LIMIT_REQUESTS) {
        throw new HttpError(429, 'Bạn đã dùng hết lượt AI tạm thời. Vui lòng thử lại sau vài phút.');
      }
      if (!usage || currentTime - usage.startedAt >= RATE_LIMIT_WINDOW_MS) {
        userRequests.set(authData.user.id, { startedAt: currentTime, count: 1 });
      } else {
        usage.count += 1;
      }

      const { data: profile, error: profileError } = await userSupabase
        .from('profiles')
        .select('role')
        .eq('user_id', authData.user.id)
        .maybeSingle();
      if (profileError) {
        throw new HttpError(503, 'Không thể kiểm tra quyền tài khoản. Vui lòng thử lại.');
      }
      if (!profile || !['user', 'admin'].includes(profile.role)) {
        throw new HttpError(403, 'Không tìm thấy quyền truy cập hợp lệ cho tài khoản.');
      }
      if (isExtract && profile.role !== 'admin') {
        throw new HttpError(403, 'Chỉ quản trị viên được thu thập dữ liệu giá bằng AI.');
      }

      const geminiBody = isExtract
        ? buildExtractionRequest(extractionInput)
        : {
          contents: [{ parts: [{ text: buildPrompt(body.metrics, body.question || '', profile.role) }] }],
          // Mô hình có suy nghĩ (thinking): token suy nghĩ tính chung vào maxOutputTokens, nên cần dư địa lớn
          generationConfig: { temperature: 0.4, maxOutputTokens: 8192 },
        };
      const result = await callGeminiWithFallback({
        fetchImpl,
        apiKey,
        geminiBody,
        models: modelCandidates,
        retryDelays,
        geminiTimeoutMs,
      });

      if (isExtract) {
        let extraction;
        try {
          extraction = parseExtractionResponse(result);
        } catch (error) {
          throw new HttpError(502, error.message);
        }
        sendJson(response, 200, extraction);
        return;
      }

      // Ghép mọi phần văn bản, bỏ phần suy nghĩ (thought) nếu mô hình trả về
      const reply = (result?.candidates?.[0]?.content?.parts || [])
        .filter((part) => !part.thought && typeof part.text === 'string')
        .map((part) => part.text)
        .join('')
        .trim();
      if (typeof reply !== 'string' || !reply.trim()) {
        throw new HttpError(502, 'AI không trả về nội dung phân tích.');
      }
      sendJson(response, 200, { reply: reply.trim() });
    } catch (error) {
      if (error instanceof HttpError) {
        sendJson(response, error.status, { error: error.message });
        return;
      }
      console.error('AI proxy request failed:', error.message);
      sendJson(response, 500, { error: 'Đã xảy ra lỗi khi xử lý yêu cầu AI.' });
    }
  });
}
