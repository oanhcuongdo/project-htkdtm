<<<<<<< HEAD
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
=======
import React, { useState } from 'react';
import { Sparkles, CheckCircle2, AlertTriangle, TrendingUp, Info, Copy, Check } from 'lucide-react';
import { useAuth } from '../auth/AuthContext';
import { useHotelData } from '../data/HotelDataProvider';
import { analyzeHotelPerformance } from '../services/aiAssistant';
import { buildAiBenchmarkSummary } from '../services/kpiInsights';

/**
 * Chuyển đổi văn bản inline có **in đậm** hoặc `code` thành React elements
 */
function renderInlineMarkdown(text) {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((token, index) => {
    if (token.startsWith('**') && token.endsWith('**')) {
      return (
        <strong key={index} style={{ color: '#0f172a', fontWeight: 600 }}>
          {token.slice(2, -2)}
        </strong>
      );
    }
    if (token.startsWith('`') && token.endsWith('`')) {
      return (
        <code
          key={index}
          style={{
            background: '#e2e8f0',
            padding: '1px 6px',
            borderRadius: '4px',
            fontSize: '12.5px',
            color: '#1e293b',
          }}
        >
          {token.slice(1, -1)}
        </code>
      );
    }
    return token;
  });
}

/**
 * Xác định màu sắc & icon cho từng tiêu đề mục của AI
 */
function getSectionTheme(title) {
  const lower = title.toLowerCase();
  if (lower.includes('cơ hội') || lower.includes('đề xuất') || lower.includes('khuyến nghị')) {
    return {
      icon: TrendingUp,
      accent: '#16a34a',
      bg: '#f0fdf4',
      border: '#bbf7d0',
    };
  }
  if (lower.includes('rủi ro') || lower.includes('cảnh báo') || lower.includes('lưu ý')) {
    return {
      icon: AlertTriangle,
      accent: '#d97706',
      bg: '#fffbeb',
      border: '#fde68a',
    };
  }
  if (lower.includes('điểm đáng chú ý') || lower.includes('tổng quan') || lower.includes('phân tích')) {
    return {
      icon: CheckCircle2,
      accent: '#2563eb',
      bg: '#eff6ff',
      border: '#bfdbfe',
    };
  }
  return {
    icon: Info,
    accent: '#475569',
    bg: '#f8fafc',
    border: '#e2e8f0',
  };
}

/**
 * Component hiển thị báo cáo phản hồi từ Gemini dưới dạng thẻ phân tích trực quan
 */
function FormattedAiReport({ content }) {
  const lines = content.split('\n');
  const blocks = [];
  let currentSection = null;

  lines.forEach((rawLine) => {
    const line = rawLine.trim();
    if (!line) return;

    // Nhận diện tiêu đề dạng ### Tiêu đề hoặc **Tiêu đề:** đứng riêng một dòng
    const headingMatch = line.match(/^#{1,4}\s+(.+)$/);
    if (headingMatch) {
      if (currentSection) blocks.push(currentSection);
      currentSection = {
        title: headingMatch[1].replace(/\*\*/g, '').trim(),
        items: [],
      };
      return;
    }

    // Nhận diện gạch đầu dòng (* hoặc - hoặc số thứ tự 1.)
    const bulletMatch = line.match(/^([*\-•]|\d+\.)\s+(.+)$/);
    if (bulletMatch) {
      if (!currentSection) {
        currentSection = { title: null, items: [] };
      }
      currentSection.items.push({ type: 'bullet', text: bulletMatch[2] });
      return;
    }

    // Đoạn văn thông thường
    if (!currentSection) {
      currentSection = { title: null, items: [] };
    }
    currentSection.items.push({ type: 'paragraph', text: line });
  });

  if (currentSection) blocks.push(currentSection);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '14px', marginTop: '6px' }}>
      {blocks.map((block, blockIdx) => {
        if (!block.title) {
          return (
            <div
              key={blockIdx}
              style={{
                background: '#f8fafc',
                border: '1px solid #e2e8f0',
                borderRadius: '10px',
                padding: '12px 16px',
                fontSize: '14px',
                lineHeight: 1.65,
                color: '#334155',
              }}
            >
              {block.items.map((item, idx) =>
                item.type === 'bullet' ? (
                  <div key={idx} style={{ display: 'flex', gap: '8px', marginBottom: '6px' }}>
                    <span style={{ color: '#3268e9', fontWeight: 700 }}>•</span>
                    <span>{renderInlineMarkdown(item.text)}</span>
                  </div>
                ) : (
                  <p key={idx} style={{ margin: idx === block.items.length - 1 ? 0 : '0 0 8px 0' }}>
                    {renderInlineMarkdown(item.text)}
                  </p>
                )
              )}
            </div>
          );
        }

        const theme = getSectionTheme(block.title);
        const SectionIcon = theme.icon;

        return (
          <div
            key={blockIdx}
            style={{
              background: '#ffffff',
              border: `1px solid ${theme.border}`,
              borderLeft: `4px solid ${theme.accent}`,
              borderRadius: '10px',
              padding: '14px 16px',
              boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                marginBottom: '10px',
                paddingBottom: '8px',
                borderBottom: `1px solid ${theme.bg}`,
              }}
            >
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  width: '26px',
                  height: '26px',
                  borderRadius: '7px',
                  background: theme.bg,
                  color: theme.accent,
                }}
              >
                <SectionIcon size={15} />
              </span>
              <h4
                style={{
                  margin: 0,
                  fontSize: '14.5px',
                  fontWeight: 700,
                  color: '#0f172a',
                  letterSpacing: '-0.01em',
                }}
              >
                {block.title}
              </h4>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {block.items.map((item, idx) =>
                item.type === 'bullet' ? (
                  <div
                    key={idx}
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      gap: '10px',
                      fontSize: '13.8px',
                      lineHeight: 1.65,
                      color: '#334155',
                    }}
                  >
                    <span
                      style={{
                        width: '6px',
                        height: '6px',
                        borderRadius: '50%',
                        background: theme.accent,
                        marginTop: '8px',
                        flexShrink: 0,
                      }}
                    />
                    <div style={{ flex: 1 }}>{renderInlineMarkdown(item.text)}</div>
                  </div>
                ) : (
                  <p
                    key={idx}
                    style={{
                      margin: 0,
                      fontSize: '13.8px',
                      lineHeight: 1.65,
                      color: '#334155',
                    }}
                  >
                    {renderInlineMarkdown(item.text)}
                  </p>
                )
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default function AiInsightsPanel({ role = 'user' }) {
  const { session } = useAuth();
  const { hotels, priceRecords, performanceRecords } = useHotelData();
  const [question, setQuestion] = useState('');
  const [insight, setInsight] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);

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
    if (event) event.preventDefault();
    setLoading(true);
    setError('');
    setCopied(false);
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

  function handleCopy() {
    if (!insight) return;
    navigator.clipboard?.writeText(insight);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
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
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
          {insight && (
            <button
              type="button"
              className="button button-outline"
              onClick={handleCopy}
              title="Sao chép nội dung báo cáo"
            >
              {copied ? <Check size={14} /> : <Copy size={14} />}
              {copied ? 'Đã chép' : 'Sao chép'}
            </button>
          )}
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
        <FormattedAiReport content={insight} />
      ) : (
        <div className="empty-state">
          Nhấn &ldquo;Phân tích ngay&rdquo; để nhận báo cáo tóm tắt và khuyến nghị giá phòng từ AI.
        </div>
      )}
    </section>
  );
>>>>>>> 1d5d36ddef0930f4a950957b513b4d95175a1964
}