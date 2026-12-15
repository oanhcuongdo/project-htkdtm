import React, { useState } from 'react';
import { Sparkles } from 'lucide-react';
import { useAuth } from '../auth/AuthContext';
import { useHotelData } from '../data/HotelDataProvider';
import { analyzeHotelPerformance } from '../services/aiAssistant';
import { buildAiBenchmarkSummary } from '../services/kpiInsights';

export default function AiInsightsPanel({ role = 'user' }) {
  const { session } = useAuth();
  const { hotels, priceRecords, performanceRecords } = useHotelData();
  const [question, setQuestion] = useState('');
  const [insight, setInsight] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const ready = Boolean(session?.access_token);
  const hasSourceData = hotels.length > 0 || priceRecords.length > 0 || performanceRecords.length > 0;
  const quickPrompts = role === 'admin'
    ? [
        'Snapshot nào có dấu hiệu bất thường cần kiểm tra?',
        'Khách sạn nào nên ưu tiên can thiệp công suất hôm nay?',
        'Lập danh sách 3 công việc vận hành dựa trên dữ liệu.',
      ]
    : [
        'Khách sạn nào có vị thế giá đáng theo dõi?',
        'Cơ hội tăng giá đang ở phân khúc nào?',
        'Rủi ro công suất nào cần lưu ý trong kỳ tới?',
      ];

  async function handleAnalyze(event) {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      const payload = buildAiBenchmarkSummary(hotels, priceRecords, performanceRecords);
      const result = await analyzeHotelPerformance(payload, question);
      setInsight(result);
    } catch (err) {
      setError(err.message || 'Không thể phân tích dữ liệu bằng AI.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="panel panel-full">
      <div className="panel-heading">
        <div>
          <h2>{role === 'admin' ? 'AI giám sát vận hành & dữ liệu' : 'AI tư vấn cơ hội khách sạn'}</h2>
          <p>{role === 'admin'
            ? 'Kiểm soát ngoại lệ, ưu tiên công việc vận hành và phát hiện rủi ro trong snapshot'
            : 'Tóm tắt cơ hội thị trường, rủi ro công suất và bước xem xét tiếp theo'}</p>
        </div>
        <button
          type="button"
          className="button button-primary"
          disabled={!ready || !hasSourceData || loading}
          onClick={handleAnalyze}
        >
          <Sparkles size={15} />
          {loading ? 'Đang phân tích...' : 'Phân tích ngay'}
        </button>
      </div>

      {!ready && (
        <div className="read-only-note">
          Đăng nhập để dùng AI. Khóa Gemini được cấu hình ở backend trong <code>src/backend/.env</code>, không đặt trong frontend.
        </div>
      )}
      {ready && (
        <div className="read-only-note">
          AI kết nối qua backend. Hãy đảm bảo backend đã chạy và có <code>GEMINI_API_KEY</code>.
        </div>
      )}

      <form onSubmit={handleAnalyze} style={{ display: 'flex', gap: '8px', marginBottom: '12px' }}>
        <input
          className="filter-input"
          style={{ flex: 1 }}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder={role === 'admin'
            ? 'Ví dụ: Snapshot nào bất thường? Công việc vận hành ưu tiên hôm nay?'
            : 'Ví dụ: Khách sạn nào phù hợp để theo dõi hoặc có rủi ro công suất?'}
          disabled={!ready || loading}
        />
      </form>
      <div className="ai-quick-prompts" aria-label="Câu hỏi gợi ý">
        {quickPrompts.map((prompt) => (
          <button
            type="button"
            key={prompt}
            onClick={() => setQuestion(prompt)}
            disabled={!ready || loading}
          >
            {prompt}
          </button>
        ))}
      </div>

      {error && <div className="auth-error" role="alert">{error}</div>}

      {insight ? (
        <div style={{ whiteSpace: 'pre-line', lineHeight: 1.6, fontSize: '14px' }}>{insight}</div>
      ) : (
        <div className="empty-state">
          Nhấn &ldquo;Phân tích ngay&rdquo; để nhận báo cáo tóm tắt và khuyến nghị giá phòng từ AI.
        </div>
      )}
    </section>
  );
}