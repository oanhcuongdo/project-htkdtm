import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Sparkles, Send, RotateCcw, Copy, Check, Bot, User,
  CheckCircle2, AlertTriangle, TrendingUp, Info, Database,
} from 'lucide-react';
import { useAuth } from '../auth/AuthContext';
import { useHotelData } from '../data/HotelDataProvider';
import { analyzeHotelPerformance } from '../services/aiAssistant';
import { buildAiBenchmarkSummary } from '../services/kpiInsights';
import { answerBiQuestionLocally, buildCopilotContext } from '../services/biCopilot';

function renderInlineMarkdown(text) {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((token, index) => {
    if (token.startsWith('**') && token.endsWith('**')) {
      return <strong key={index}>{token.slice(2, -2)}</strong>;
    }
    if (token.startsWith('`') && token.endsWith('`')) {
      return <code key={index} className="copilot-code">{token.slice(1, -1)}</code>;
    }
    return token;
  });
}

function getSectionTone(title) {
  const lower = title.toLowerCase();
  if (lower.includes('cơ hội') || lower.includes('đề xuất') || lower.includes('khuyến nghị') || lower.includes('hành động')) {
    return { icon: TrendingUp, tone: 'positive' };
  }
  if (lower.includes('rủi ro') || lower.includes('cảnh báo') || lower.includes('bất thường')) {
    return { icon: AlertTriangle, tone: 'warning' };
  }
  if (lower.includes('tổng quan') || lower.includes('phân tích') || lower.includes('báo cáo') || lower.includes('dự báo') || lower.includes('hồ sơ')) {
    return { icon: CheckCircle2, tone: 'info' };
  }
  return { icon: Info, tone: 'neutral' };
}

function FormattedAiReport({ content }) {
  const lines = content.split('\n');
  const blocks = [];
  let currentSection = null;

  lines.forEach((rawLine) => {
    const line = rawLine.trim();
    if (!line) return;

    const headingMatch = line.match(/^#{1,4}\s+(.+)$/);
    if (headingMatch) {
      if (currentSection) blocks.push(currentSection);
      currentSection = { title: headingMatch[1].replace(/\*\*/g, '').trim(), items: [] };
      return;
    }

    const bulletMatch = line.match(/^([*\-•]|\d+\.)\s+(.+)$/);
    if (bulletMatch) {
      if (!currentSection) currentSection = { title: null, items: [] };
      currentSection.items.push({ type: 'bullet', text: bulletMatch[2] });
      return;
    }

    if (!currentSection) currentSection = { title: null, items: [] };
    currentSection.items.push({ type: 'paragraph', text: line });
  });

  if (currentSection) blocks.push(currentSection);

  return (
    <div className="copilot-report">
      {blocks.map((block, blockIdx) => {
        if (!block.title) {
          return (
            <div key={blockIdx} className="copilot-section tone-neutral">
              {block.items.map((item, idx) => (
                <p key={idx} className={item.type === 'bullet' ? 'copilot-bullet' : ''}>
                  {renderInlineMarkdown(item.text)}
                </p>
              ))}
            </div>
          );
        }

        const { icon: SectionIcon, tone } = getSectionTone(block.title);
        return (
          <div key={blockIdx} className={`copilot-section tone-${tone}`}>
            <div className="copilot-section-head">
              <span className="copilot-section-icon"><SectionIcon size={14} /></span>
              <h4>{block.title}</h4>
            </div>
            <div className="copilot-section-body">
              {block.items.map((item, idx) => (
                <p key={idx} className={item.type === 'bullet' ? 'copilot-bullet' : ''}>
                  {renderInlineMarkdown(item.text)}
                </p>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}

const THINKING_STEPS = [
  'Đang đọc dữ liệu khách sạn và snapshot giá...',
  'Đang phân tích chỉ số KPI, mùa vụ & xu hướng...',
  'Đang tổng hợp nhận xét và đề xuất...',
];

export default function AiInsightsPanel({ role = 'user' }) {
  const { session } = useAuth();
  const { hotels, cities, priceRecords, performanceRecords } = useHotelData();
  const [scopeCity, setScopeCity] = useState('Tất cả');
  const [scopeStars, setScopeStars] = useState('Tất cả');
  const [engineMode, setEngineMode] = useState('auto'); // 'auto' | 'gemini'
  const [question, setQuestion] = useState('');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [thinkingStep, setThinkingStep] = useState(0);
  const [copiedId, setCopiedId] = useState(null);
  const threadEndRef = useRef(null);

  useEffect(() => {
    if (!loading) {
      setThinkingStep(0);
      return undefined;
    }
    const timer = window.setInterval(() => {
      setThinkingStep((step) => (step + 1) % THINKING_STEPS.length);
    }, 550);
    return () => window.clearInterval(timer);
  }, [loading]);

  const canUseGemini = Boolean(session?.access_token);

  const scopedData = useMemo(() => {
    const scopedHotels = hotels.filter((hotel) =>
      (scopeCity === 'Tất cả' || hotel.city === scopeCity) &&
      (scopeStars === 'Tất cả' || `${hotel.stars} sao` === scopeStars));
    const allowedIds = new Set(scopedHotels.map((hotel) => hotel.id));

    return {
      hotels: scopedHotels,
      priceRecords: priceRecords.filter((record) => allowedIds.has(record.hotelId)),
      performanceRecords: performanceRecords.filter((record) => allowedIds.has(record.hotelId)),
    };
  }, [hotels, priceRecords, performanceRecords, scopeCity, scopeStars]);

  const copilotContext = useMemo(
    () => buildCopilotContext(scopedData),
    [scopedData],
  );

  const hasSourceData = copilotContext.totals.hotelCount > 0
    || copilotContext.totals.priceCount > 0
    || copilotContext.totals.performanceCount > 0;

  const quickPrompts = role === 'admin'
    ? [
        'Tổng quan toàn danh mục & chỉ số KPI hiện tại',
        'Snapshot nào có dấu hiệu bất thường cần kiểm tra?',
        'Dự báo doanh thu 3 tháng tới & tháng cao điểm mùa vụ',
        'Khách sạn nào có rủi ro công suất cần can thiệp?',
        'Phân tích Pareto 80/20 và khu vực dẫn đầu doanh thu',
      ]
    : [
        'Tổng quan thị trường & top khách sạn RevPAR cao nhất',
        'Cơ hội tăng giá phòng đang nằm ở khách sạn nào?',
        'Dự báo doanh thu 3 tháng tới & tính mùa vụ',
        'Rủi ro công suất thấp cần lưu ý',
        'So sánh doanh thu theo khu vực & Pareto 80/20',
      ];

  async function submitQuestion(rawPrompt) {
    const promptText = String(rawPrompt ?? question).trim() || quickPrompts[0];
    if (!hasSourceData || loading) return;

    const userMsg = {
      id: `u-${Date.now()}`,
      sender: 'user',
      text: promptText,
    };
    setMessages((prev) => [...prev, userMsg]);
    setQuestion('');
    setLoading(true);
    window.setTimeout(() => {
      threadEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }, 40);

    const startedAt = Date.now();
    try {
      let reply = null;

      if (engineMode === 'gemini' && canUseGemini) {
        try {
          const payload = buildAiBenchmarkSummary(
            scopedData.hotels,
            scopedData.priceRecords,
            scopedData.performanceRecords,
          );
          const geminiText = await analyzeHotelPerformance(payload, promptText);
          reply = {
            text: geminiText,
            highlights: [],
            table: null,
            source: 'gemini',
          };
        } catch {
          // Tự động chuyển sang BI Engine cục bộ khi dịch vụ ngoài chưa phản hồi
          reply = answerBiQuestionLocally(promptText, copilotContext, role);
        }
      } else {
        reply = answerBiQuestionLocally(promptText, copilotContext, role);
      }

      const elapsed = Date.now() - startedAt;
      if (elapsed < 1650) {
        await new Promise((resolve) => window.setTimeout(resolve, 1650 - elapsed));
      }

      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now() + 1}`,
          sender: 'assistant',
          ...reply,
        },
      ]);
    } finally {
      setLoading(false);
      window.setTimeout(() => {
        threadEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }, 40);
    }
  }

  function handleFormSubmit(event) {
    event.preventDefault();
    submitQuestion(question);
  }

  function handleCopy(msg) {
    navigator.clipboard?.writeText(msg.text);
    setCopiedId(msg.id);
    window.setTimeout(() => setCopiedId(null), 1800);
  }

  return (
    <section className="panel panel-full copilot-panel">
      <div className="panel-heading copilot-header">
        <div className="copilot-title-wrap">
          <span className="copilot-avatar"><Sparkles size={16} /></span>
          <div>
            <h2>{role === 'admin' ? 'Trợ lý BI Giám sát & Vận hành' : 'Trợ lý BI Phân tích Thị trường'}</h2>
            <p>
              Phân tích trực tiếp trên toàn bộ dữ liệu thực tế: KPI, Pareto 80/20, dự báo OLS, mùa vụ và bất thường giá.
            </p>
          </div>
        </div>
        <div className="copilot-header-actions">
          <span className="copilot-scope-pill" title="Phạm vi dữ liệu đang được nạp vào Trợ lý BI">
            <Database size={12} />
            {copilotContext.totals.hotelCount} KS · {copilotContext.totals.priceCount} giá · {copilotContext.totals.performanceCount} kỳ KPI
          </span>
          {messages.length > 0 && (
            <button
              type="button"
              className="button button-outline"
              onClick={() => setMessages([])}
              title="Bắt đầu hội thoại mới"
            >
              <RotateCcw size={13} />
              Làm mới
            </button>
          )}
        </div>
      </div>

      <div className="copilot-toolbar">
        <div className="copilot-scope-filters">
          <label>
            <span>Khu vực</span>
            <select value={scopeCity} onChange={(e) => setScopeCity(e.target.value)}>
              <option value="Tất cả">Toàn bộ khu vực</option>
              {cities.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          <label>
            <span>Hạng sao</span>
            <select value={scopeStars} onChange={(e) => setScopeStars(e.target.value)}>
              <option value="Tất cả">Tất cả hạng sao</option>
              {['5 sao', '4 sao', '3 sao', '2 sao'].map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
        </div>
        <div className="segmented-toggle" title="Chọn bộ máy phân tích">
          <button
            type="button"
            className={engineMode === 'auto' ? 'active' : ''}
            onClick={() => setEngineMode('auto')}
          >
            BI Engine (Tức thì)
          </button>
          <button
            type="button"
            className={engineMode === 'gemini' ? 'active' : ''}
            onClick={() => setEngineMode('gemini')}
            disabled={!canUseGemini}
            title={canUseGemini ? 'Phân tích nâng cao bằng Gemini AI' : 'Đăng nhập để dùng Gemini AI'}
          >
            Gemini AI
          </button>
        </div>
      </div>

      <div className="copilot-thread">
        {messages.length === 0 ? (
          <div className="copilot-welcome">
            <div className="copilot-welcome-icon"><Bot size={22} /></div>
            <h3>Bạn muốn phân tích điều gì từ dữ liệu khách sạn?</h3>
            <p>
              Chọn một câu hỏi gợi ý bên dưới hoặc gõ tên khách sạn / khu vực / chỉ số cần phân tích (ví dụ: <em>&ldquo;Dự báo 3 tháng tới&rdquo;</em>, <em>&ldquo;Snapshot bất thường&rdquo;</em>, <em>&ldquo;Pareto 80/20&rdquo;</em>).
            </p>
            <div className="ai-quick-prompts copilot-prompts-grid">
              {quickPrompts.map((prompt) => (
                <button
                  type="button"
                  key={prompt}
                  disabled={!hasSourceData || loading}
                  onClick={() => submitQuestion(prompt)}
                >
                  <Sparkles size={12} />
                  <span>{prompt}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((msg) => (
              <div key={msg.id} className={`copilot-msg copilot-msg-${msg.sender}`}>
                <div className="copilot-msg-avatar">
                  {msg.sender === 'user' ? <User size={14} /> : <Bot size={14} />}
                </div>
                <div className="copilot-msg-content">
                  {msg.sender === 'user' ? (
                    <div className="copilot-user-bubble">{msg.text}</div>
                  ) : (
                    <div className="copilot-ai-bubble">
                      <div className="copilot-ai-meta">
                        <span className={`copilot-source-badge ${msg.source === 'gemini' ? 'gemini' : 'local'}`}>
                          {msg.source === 'gemini' ? 'Gemini AI' : 'BI Analytics Engine'}
                        </span>
                        <button
                          type="button"
                          className="copilot-copy-btn"
                          onClick={() => handleCopy(msg)}
                          title="Sao chép báo cáo"
                        >
                          {copiedId === msg.id ? <Check size={12} /> : <Copy size={12} />}
                          {copiedId === msg.id ? 'Đã chép' : 'Sao chép'}
                        </button>
                      </div>

                      {msg.fallbackNote && (
                        <div className="copilot-fallback-note">{msg.fallbackNote}</div>
                      )}

                      {msg.highlights?.length > 0 && (
                        <div className="copilot-highlights">
                          {msg.highlights.map((item) => (
                            <div key={item.label} className="copilot-highlight-chip">
                              <span>{item.label}</span>
                              <b>{item.value}</b>
                            </div>
                          ))}
                        </div>
                      )}

                      <FormattedAiReport content={msg.text} />

                      {msg.table && (
                        <div className="table-wrap copilot-inline-table">
                          <table>
                            <thead>
                              <tr>
                                {msg.table.columns.map((col) => <th key={col}>{col}</th>)}
                              </tr>
                            </thead>
                            <tbody>
                              {msg.table.rows.map((row, idx) => (
                                <tr key={idx}>
                                  {row.cells.map((cell, cIdx) => (
                                    <td key={cIdx}>
                                      {cIdx === 0 && row.hotelId ? (
                                        <Link to={`/hotels/${row.hotelId}`} className="copilot-hotel-link">
                                          <b>{cell}</b>
                                        </Link>
                                      ) : cIdx === 0 ? <b>{cell}</b> : cell}
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}
            {loading && (
              <div className="copilot-msg copilot-msg-assistant">
                <div className="copilot-msg-avatar"><Bot size={14} /></div>
                <div className="copilot-ai-bubble copilot-typing" role="status" aria-live="polite">
                  <div className="copilot-thinking-head">
                    <Sparkles size={14} className="copilot-thinking-icon" />
                    <span>Đang suy nghĩ</span>
                    <span className="copilot-thinking-dots" aria-hidden="true"><i /><i /><i /></span>
                  </div>
                  <small className="copilot-thinking-step">{THINKING_STEPS[thinkingStep]}</small>
                </div>
              </div>
            )}
            <div ref={threadEndRef} />
          </>
        )}
      </div>

      {messages.length > 0 && (
        <div className="ai-quick-prompts copilot-followup-prompts">
          {quickPrompts.slice(0, 4).map((prompt) => (
            <button
              type="button"
              key={prompt}
              disabled={!hasSourceData || loading}
              onClick={() => submitQuestion(prompt)}
            >
              {prompt}
            </button>
          ))}
        </div>
      )}

      <form className="copilot-input-bar" onSubmit={handleFormSubmit}>
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Đặt câu hỏi BI (VD: Dự báo 3 tháng tới? Bất thường giá? Tên một khách sạn cụ thể...)"
          disabled={!hasSourceData || loading}
        />
        <button
          type="submit"
          className="button button-primary"
          disabled={!hasSourceData || loading}
        >
          <Send size={14} />
          Phân tích
        </button>
      </form>
    </section>
  );
}
