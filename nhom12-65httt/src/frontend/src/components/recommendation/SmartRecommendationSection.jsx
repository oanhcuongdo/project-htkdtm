import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowRight,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  RotateCcw,
  Sliders,
  Sparkles,
  Wand2,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { ListingSkeleton } from '../common/ListingSkeleton';
import { ListingCard } from '../listing/ListingCard';
import { useSession } from '../../contexts/SessionContext';
import { fetchDistrictStats, fetchSmartRecommendations } from '../../services/listingService';
import { fetchUniversities } from '../../services/mapService';
import { formatVND } from '../../utils/formatters';

const PRIORITY_OPTIONS = [
  ['balanced', 'Cân bằng tổng thể'],
  ['best_value', 'Ưu tiên giá hời'],
  ['low_risk', 'An toàn · ít rủi ro'],
  ['near_university', 'Gần trường học'],
  ['full_amenities', 'Đầy đủ tiện nghi'],
];

const STRATEGY_LABELS = {
  hybrid_behavior_vector: 'Hành vi + AI Vector',
  vector_context: 'AI Vector + Ngữ cảnh',
  behavior_profile: 'Theo lịch sử xem & lưu',
  context_profile: 'Theo nhu cầu cá nhân',
  cold_start_value_trust: 'Giá tốt & An toàn nổi bật',
};

const QUICK_PERSONAS = [
  {
    id: 'tlu-student',
    label: 'Sinh viên Thủy Lợi ≤ 3.5tr',
    prefs: {
      target_university: 'Đại học Thủy Lợi (TLU)',
      preferred_districts: ['Quận Đống Đa', 'Quận Thanh Xuân'],
      max_budget: '3500000',
      min_area: '18',
      priority: 'near_university',
      context_note: 'gần Đại học Thủy Lợi giờ tự do sạch sẽ',
    },
  },
  {
    id: 'best-deal',
    label: 'Giá hời · An toàn cao',
    prefs: {
      target_university: '',
      preferred_districts: [],
      max_budget: '4000000',
      min_area: '',
      priority: 'best_value',
      context_note: 'chính chủ giá tốt thông tin đầy đủ an toàn',
    },
  },
  {
    id: 'full-ccmn',
    label: 'CCMN đầy đủ tiện nghi',
    prefs: {
      target_university: '',
      preferred_districts: ['Quận Cầu Giấy', 'Quận Đống Đa'],
      max_budget: '5500000',
      min_area: '25',
      priority: 'full_amenities',
      context_note: 'chung cư mini đầy đủ điều hòa nóng lạnh máy giặt thang máy',
    },
  },
  {
    id: 'quiet-study',
    label: 'Yên tĩnh · Không chung chủ',
    prefs: {
      target_university: '',
      preferred_districts: [],
      max_budget: '4500000',
      min_area: '20',
      priority: 'balanced',
      context_note: 'yên tĩnh học tập ban công thoáng giờ giấc tự do không chung chủ',
    },
  },
];

const DEFAULT_PREFS = {
  target_university: '',
  preferred_districts: [],
  max_budget: '',
  min_area: '',
  priority: 'balanced',
  context_note: '',
};

function normalizeSavedPrefs(parsed) {
  const districts = Array.isArray(parsed?.preferred_districts)
    ? parsed.preferred_districts
    : typeof parsed?.preferred_districts_text === 'string'
      ? parsed.preferred_districts_text.split(',').map((s) => s.trim()).filter(Boolean)
      : [];
  return {
    ...DEFAULT_PREFS,
    ...parsed,
    preferred_districts: districts,
  };
}

function loadSavedPrefs(sessionId) {
  try {
    const raw = localStorage.getItem(`smartrent_pref_${sessionId}`);
    return raw ? normalizeSavedPrefs(JSON.parse(raw)) : DEFAULT_PREFS;
  } catch {
    return DEFAULT_PREFS;
  }
}

export function SmartRecommendationSection({
  limit = 6,
  collapsible = true,
  showFullPageLink = false,
  showBreakdownByDefault = true,
}) {
  const { sessionId, user } = useSession();
  const [expanded, setExpanded] = useState(true);
  const [showCustomize, setShowCustomize] = useState(false);
  const [prefs, setPrefs] = useState(() => loadSavedPrefs(sessionId));
  const [draft, setDraft] = useState(() => loadSavedPrefs(sessionId));
  const [excludedIds, setExcludedIds] = useState([]);

  const { data: universities = [] } = useQuery({
    queryKey: ['map-universities'],
    queryFn: fetchUniversities,
    staleTime: 30 * 60_000,
  });

  const { data: districtStats = [] } = useQuery({
    queryKey: ['district-stats'],
    queryFn: fetchDistrictStats,
    staleTime: 10 * 60_000,
  });

  const districtOptions = districtStats
    .map((d) => d.district)
    .filter((d) => d && d !== 'Khác');

  const payload = {
    session_id: sessionId,
    target_university: prefs.target_university.trim() || null,
    preferred_districts: prefs.preferred_districts,
    max_budget: prefs.max_budget ? Number(prefs.max_budget) : null,
    min_area: prefs.min_area ? Number(prefs.min_area) : null,
    priority: prefs.priority || 'balanced',
    context_note: prefs.context_note.trim() || null,
    exclude_ids: excludedIds,
    limit,
  };

  const { data, isLoading, isFetching, isError, refetch } = useQuery({
    queryKey: ['smart-recommendations', sessionId, user?.user_id, prefs, excludedIds, limit],
    queryFn: () => fetchSmartRecommendations(payload),
    staleTime: 60_000,
  });

  const persistPrefs = (nextPrefs) => {
    setPrefs(nextPrefs);
    setDraft(nextPrefs);
    try {
      localStorage.setItem(`smartrent_pref_${sessionId}`, JSON.stringify(nextPrefs));
    } catch {
      /* Storage may be unavailable. */
    }
  };

  const savePrefs = (event) => {
    event.preventDefault();
    persistPrefs(draft);
    setShowCustomize(false);
  };

  const applyPersona = (persona) => {
    const next = { ...DEFAULT_PREFS, ...persona.prefs };
    setExcludedIds([]);
    persistPrefs(next);
  };

  const toggleDraftDistrict = (district) => {
    setDraft((curr) => {
      const exists = curr.preferred_districts.includes(district);
      return {
        ...curr,
        preferred_districts: exists
          ? curr.preferred_districts.filter((d) => d !== district)
          : [...curr.preferred_districts, district],
      };
    });
  };

  const resetPrefs = () => {
    setExcludedIds([]);
    setDraft(DEFAULT_PREFS);
    setPrefs(DEFAULT_PREFS);
    try {
      localStorage.removeItem(`smartrent_pref_${sessionId}`);
    } catch {
      /* Ignore storage error. */
    }
  };

  const handleDismiss = (factId) => {
    setExcludedIds((prev) => (prev.includes(factId) ? prev : [...prev, factId]));
  };

  const items = data?.items || [];
  const strategyLabel = STRATEGY_LABELS[data?.strategy] || 'Gợi ý thông minh';
  const summary = data?.profile_summary || {};
  const budgetHint = summary.target_budget;
  const learnedDistricts = Array.isArray(summary.preferred_districts) ? summary.preferred_districts : [];

  return (
    <section
      aria-label="Gợi ý thông minh dành riêng cho bạn"
      className="rounded-3xl border border-teal-200/80 bg-gradient-to-br from-white via-[#F0FDFA] to-sky-50/60 p-5 shadow-xs sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#134E4A] px-3 py-1 text-[11px] font-bold text-white">
              <Wand2 className="h-3.5 w-3.5" /> GỢI Ý THÔNG MINH
            </span>
            <span className="rounded-full bg-white px-2.5 py-1 text-[11px] font-semibold text-[#0F766E] ring-1 ring-teal-200">
              {strategyLabel}
            </span>
            {data?.vector_enabled && (
              <span className="rounded-full bg-sky-50 px-2.5 py-1 text-[11px] font-semibold text-[#0369A1] ring-1 ring-sky-200">
                pgvector 768d
              </span>
            )}
          </div>
          <h2 className="mt-2.5 text-lg font-bold text-[#134E4A] sm:text-xl">
            Đề xuất chủ động dành riêng cho bạn
          </h2>
          <p className="mt-1 text-xs text-slate-600 sm:text-sm">
            Tổng hợp từ lịch sử xem, phòng đã lưu, ngữ nghĩa mô tả và mức giá tốt so với khu vực.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowCustomize((v) => !v)}
            className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-teal-200 bg-white px-3.5 py-2 text-xs font-semibold text-[#134E4A] transition hover:bg-teal-50 sm:text-sm"
          >
            <Sliders className="h-4 w-4 text-[#0F766E]" />
            Tùy chỉnh
          </button>
          <button
            type="button"
            onClick={() => refetch()}
            disabled={isFetching}
            aria-label="Làm mới gợi ý thông minh"
            className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${isFetching ? 'animate-spin' : ''}`} />
            Làm mới
          </button>
          {showFullPageLink && (
            <Link
              to="/recommendations"
              className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-[#0F766E] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-[#115E59] sm:text-sm"
            >
              Tinh chỉnh AI
              <ArrowRight className="h-4 w-4" />
            </Link>
          )}
          {collapsible && (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              aria-label={expanded ? 'Thu gọn gợi ý' : 'Mở rộng gợi ý'}
              className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            >
              {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>
          )}
        </div>
      </div>

      {/* Quick Personas */}
      <div className="mt-4 flex flex-wrap items-center gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
          Nhu cầu nhanh:
        </span>
        {QUICK_PERSONAS.map((persona) => (
          <button
            key={persona.id}
            type="button"
            onClick={() => applyPersona(persona)}
            className={`min-h-9 rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
              prefs.context_note === persona.prefs.context_note
                ? 'border-[#0F766E] bg-[#0F766E] text-white'
                : 'border-teal-200 bg-white text-[#134E4A] hover:bg-teal-50'
            }`}
          >
            {persona.label}
          </button>
        ))}
      </div>

      {/* Hồ sơ AI đã học */}
      {(budgetHint || learnedDistricts.length > 0 || summary.interactions_used > 0 || summary.searches_used > 0 || summary.inferred_university) && (
        <div className="mt-3 flex flex-wrap items-center gap-2 rounded-2xl border border-teal-100 bg-white/85 px-3.5 py-2.5 text-xs text-slate-600">
          <span className="font-semibold text-[#134E4A]">Hồ sơ AI:</span>
          {budgetHint && (
            <span className="rounded-full bg-teal-50 px-2.5 py-0.5 font-medium text-[#0F766E]">
              Ngân sách ~{formatVND(budgetHint)}
            </span>
          )}
          {summary.inferred_university && (
            <span className="rounded-full bg-sky-50 px-2.5 py-0.5 font-medium text-[#0369A1]">
              {summary.inferred_university}
            </span>
          )}
          {learnedDistricts.length > 0 && (
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
              Khu vực: {learnedDistricts.join(', ')}
            </span>
          )}
          {(summary.interactions_used > 0 || summary.searches_used > 0) && (
            <span className="text-[11px] text-slate-500">
              ({summary.interactions_used || 0} tương tác · {summary.searches_used || 0} lượt tìm)
            </span>
          )}
          {excludedIds.length > 0 && (
            <button
              type="button"
              onClick={() => setExcludedIds([])}
              className="ml-auto inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold text-[#0369A1] hover:bg-sky-50"
            >
              <RotateCcw className="h-3 w-3" />
              Hiện lại {excludedIds.length} phòng đã bỏ qua
            </button>
          )}
        </div>
      )}

      {showCustomize && (
        <form onSubmit={savePrefs} className="mt-4 rounded-2xl border border-teal-100 bg-white p-4 shadow-xs">
          <div className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-[#134E4A]">
            <Sparkles className="h-4 w-4 text-amber-500" /> Thiết lập nhu cầu cá nhân hóa (lưu cho các lần sau)
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <label className="text-xs font-semibold text-slate-600">
              Trường ĐH / nơi làm việc
              <select
                value={draft.target_university}
                onChange={(e) => setDraft((c) => ({ ...c, target_university: e.target.value }))}
                className="mt-1 min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-normal outline-none focus:border-teal-600"
              >
                <option value="">Tất cả trường đại học</option>
                {universities.map((uni) => (
                  <option key={uni.id} value={uni.name}>
                    {uni.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="text-xs font-semibold text-slate-600">
              Ngân sách tối đa (₫/tháng)
              <input
                type="number"
                min="0"
                step="100000"
                value={draft.max_budget}
                onChange={(e) => setDraft((c) => ({ ...c, max_budget: e.target.value }))}
                placeholder="Vd: 4500000"
                className="mt-1 min-h-11 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-normal outline-none focus:border-teal-600"
              />
            </label>

            <label className="text-xs font-semibold text-slate-600">
              Diện tích tối thiểu (m²)
              <input
                type="number"
                min="0"
                step="1"
                value={draft.min_area}
                onChange={(e) => setDraft((c) => ({ ...c, min_area: e.target.value }))}
                placeholder="Vd: 20"
                className="mt-1 min-h-11 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-normal outline-none focus:border-teal-600"
              />
            </label>

            <label className="text-xs font-semibold text-slate-600">
              Ưu tiên xếp hạng
              <select
                value={draft.priority}
                onChange={(e) => setDraft((c) => ({ ...c, priority: e.target.value }))}
                className="mt-1 min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-normal outline-none focus:border-teal-600"
              >
                {PRIORITY_OPTIONS.map(([val, label]) => (
                  <option key={val} value={val}>{label}</option>
                ))}
              </select>
            </label>
          </div>

          {districtOptions.length > 0 && (
            <div className="mt-3">
              <span className="block text-xs font-semibold text-slate-600">
                Quận / huyện ưu tiên (chọn nhiều)
              </span>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {districtOptions.map((district) => {
                  const active = draft.preferred_districts.includes(district);
                  return (
                    <button
                      key={district}
                      type="button"
                      onClick={() => toggleDraftDistrict(district)}
                      className={`min-h-8 rounded-full border px-2.5 py-1 text-xs font-medium transition ${
                        active
                          ? 'border-[#0F766E] bg-[#0F766E] text-white'
                          : 'border-slate-200 bg-slate-50 text-slate-700 hover:border-teal-400'
                      }`}
                    >
                      {district}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          <label className="mt-3 block text-xs font-semibold text-slate-600">
            Ngữ cảnh / Mong muốn (AI sẽ tự suy luận thêm từ câu mô tả)
            <input
              value={draft.context_note}
              onChange={(e) => setDraft((c) => ({ ...c, context_note: e.target.value }))}
              placeholder="Vd: yên tĩnh học tập, gần ĐH Bách Khoa dưới 4 triệu, có điều hòa và ban công"
              className="mt-1 min-h-11 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-normal outline-none focus:border-teal-600"
            />
          </label>

          <div className="mt-3 flex flex-wrap items-center justify-end gap-2">
            <button
              type="button"
              onClick={resetPrefs}
              className="min-h-10 rounded-xl px-3 py-2 text-xs font-semibold text-slate-500 hover:bg-slate-100"
            >
              Đặt lại mặc định
            </button>
            <button
              type="submit"
              className="min-h-10 rounded-xl bg-[#0F766E] px-4 py-2 text-xs font-bold text-white hover:bg-[#115E59]"
            >
              Áp dụng
            </button>
          </div>
        </form>
      )}

      {expanded && (
        <div className="mt-5">
          {isLoading ? (
            <ListingSkeleton count={3} />
          ) : isError ? (
            <p className="rounded-2xl bg-white/80 p-4 text-sm text-slate-500">
              Chưa tải được gợi ý thông minh. Bạn vẫn có thể sử dụng bộ lọc tìm kiếm bên dưới.
            </p>
          ) : items.length === 0 ? (
            <p className="rounded-2xl bg-white/80 p-4 text-sm text-slate-500">
              Chưa có phòng phù hợp với gu hiện tại. Thử điều chỉnh ngân sách hoặc khu vực ưu tiên.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {items.map((item) => (
                <ListingCard
                  key={item.fact_id}
                  listing={item}
                  badgePrefix="Gợi ý"
                  onDismiss={handleDismiss}
                  showScoreBreakdown={showBreakdownByDefault}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
