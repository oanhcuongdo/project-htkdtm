import { useMemo, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  Bot,
  Building2,
  Check,
  ExternalLink,
  LayoutDashboard,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import {
  DEFAULT_SUPERSET_DASHBOARD_URL,
  DEFAULT_SUPERSET_HOME,
  getEffectiveSupersetUrl,
  MarketBICharts,
  SUPERSET_URL_STORAGE_KEY,
} from '../bi/MarketBICharts';

/**
 * Tab Tổng quan & Thị trường BI dành riêng cho Quản trị viên trong Admin Dashboard.
 */
export function AdminMarketOverviewPanel({
  biData,
  isBiLoading,
  biError,
  onReloadBi,
  anomaliesData,
  pendingReportsCount,
  onNavigateTab,
  onFilterDistrictInAnomalies,
  onAskChatbot,
}) {
  const [biSubTab, setBiSubTab] = useState('live');
  const [supersetUrl, setSupersetUrl] = useState(() => getEffectiveSupersetUrl());
  const [supersetDraft, setSupersetDraft] = useState(() => getEffectiveSupersetUrl());
  const [urlSaved, setUrlSaved] = useState(false);

  const summary = anomaliesData?.summary;
  const anomalyItems = anomaliesData?.items || [];

  const riskStats = useMemo(() => {
    const total = summary?.total_listings || 0;
    const high = summary?.high_risk_count || 0;
    const medium = summary?.medium_risk_count || 0;
    const safe = Math.max(0, total - high - medium);
    const pct = (n) => (total > 0 ? Math.round((n / total) * 100) : 0);

    const byDistrictMap = new Map();
    for (const item of anomalyItems) {
      const dist = item.district || 'Chưa rõ quận';
      const curr = byDistrictMap.get(dist) || { district: dist, count: 0, highCount: 0 };
      curr.count += 1;
      if (item.risk_level === 'high') curr.highCount += 1;
      byDistrictMap.set(dist, curr);
    }
    const topDistricts = Array.from(byDistrictMap.values())
      .sort((a, b) => b.highCount - a.highCount || b.count - a.count)
      .slice(0, 5);

    return { total, high, medium, safe, pct, topDistricts };
  }, [summary, anomalyItems]);

  const handleSaveSupersetUrl = (e) => {
    e.preventDefault();
    const cleaned = supersetDraft.trim();
    try {
      if (cleaned) {
        localStorage.setItem(SUPERSET_URL_STORAGE_KEY, cleaned);
      } else {
        localStorage.removeItem(SUPERSET_URL_STORAGE_KEY);
      }
    } catch {
      // Ignore storage errors
    }
    setSupersetUrl(cleaned || DEFAULT_SUPERSET_DASHBOARD_URL);
    setUrlSaved(true);
    setTimeout(() => setUrlSaved(false), 2000);
  };

  const handleResetSupersetUrl = () => {
    try {
      localStorage.removeItem(SUPERSET_URL_STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
    const fallback = (import.meta.env.VITE_SUPERSET_DASHBOARD_URL || DEFAULT_SUPERSET_DASHBOARD_URL).trim();
    setSupersetDraft(fallback);
    setSupersetUrl(fallback);
  };

  return (
    <div className="space-y-6">
      {/* KPI vận hành hợp nhất */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4">
        <div className="rounded-2xl border border-teal-100 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-[#475569]">
            <span>Nguồn cung đang hoạt động</span>
            <Building2 className="h-4 w-4 text-[#0F766E]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#134E4A]">
            {biData ? biData.total_active_listings.toLocaleString('vi-VN') : '—'}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-500">
            {biData ? `${biData.total_districts} quận/huyện Hà Nội` : 'Đang đồng bộ BI'}
          </p>
        </div>

        <button
          type="button"
          onClick={() => onNavigateTab('reports')}
          className="rounded-2xl border border-amber-200 bg-amber-50/50 p-4 text-left shadow-xs transition hover:border-amber-300 hover:bg-amber-50"
        >
          <div className="flex items-center justify-between text-xs font-medium text-amber-800">
            <span>Báo cáo chờ xử lý</span>
            <AlertTriangle className="h-4 w-4 text-amber-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-amber-900">
            {pendingReportsCount}
          </p>
          <p className="mt-0.5 text-[11px] text-amber-700 underline-offset-2 hover:underline">
            Mở hàng đợi kiểm duyệt →
          </p>
        </button>

        <button
          type="button"
          onClick={() => onNavigateTab('anomalies')}
          className="rounded-2xl border border-red-200 bg-red-50/50 p-4 text-left shadow-xs transition hover:border-red-300 hover:bg-red-50"
        >
          <div className="flex items-center justify-between text-xs font-medium text-red-700">
            <span>Tin rủi ro cao (≥ 50đ)</span>
            <ShieldAlert className="h-4 w-4 text-red-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-red-800">
            {summary ? summary.high_risk_count : '—'}
          </p>
          <p className="mt-0.5 text-[11px] text-red-700 underline-offset-2 hover:underline">
            Rà soát tin bất thường →
          </p>
        </button>

        <div className="rounded-2xl border border-teal-100 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-[#475569]">
            <span>Độ đầy đủ dữ liệu TB</span>
            <BarChart3 className="h-4 w-4 text-[#0369A1]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#0F766E]">
            {summary ? summary.avg_completeness_score : '—'}
            {summary && <span className="text-xs font-normal text-slate-500"> /100</span>}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-500">
            Trên {summary?.total_listings ?? 0} tin được đánh giá
          </p>
        </div>
      </div>

      {/* Sức khỏe dữ liệu & Top quận rủi ro */}
      {summary && (
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="rounded-2xl border border-teal-100 bg-white p-5 shadow-xs">
            <h2 className="text-sm font-bold text-[#134E4A]">
              Phân bổ chất lượng &amp; rủi ro nguồn cung
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Tỷ lệ tin theo ngưỡng điểm bất thường toàn hệ thống ({riskStats.total} tin).
            </p>

            <div className="mt-4 flex h-3.5 w-full overflow-hidden rounded-full bg-slate-100">
              {riskStats.pct(riskStats.safe) > 0 && (
                <div
                  style={{ width: `${riskStats.pct(riskStats.safe)}%` }}
                  className="bg-emerald-500"
                  title={`An toàn: ${riskStats.safe}`}
                />
              )}
              {riskStats.pct(riskStats.medium) > 0 && (
                <div
                  style={{ width: `${riskStats.pct(riskStats.medium)}%` }}
                  className="bg-amber-400"
                  title={`Rủi ro trung bình: ${riskStats.medium}`}
                />
              )}
              {riskStats.pct(riskStats.high) > 0 && (
                <div
                  style={{ width: `${riskStats.pct(riskStats.high)}%` }}
                  className="bg-red-500"
                  title={`Rủi ro cao: ${riskStats.high}`}
                />
              )}
            </div>

            <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
              <div className="rounded-xl bg-emerald-50 p-2.5">
                <span className="block text-emerald-700">An toàn (&lt; 25đ)</span>
                <strong className="text-sm text-emerald-900">
                  {riskStats.safe} ({riskStats.pct(riskStats.safe)}%)
                </strong>
              </div>
              <div className="rounded-xl bg-amber-50 p-2.5">
                <span className="block text-amber-800">Trung bình (25–49đ)</span>
                <strong className="text-sm text-amber-900">
                  {riskStats.medium} ({riskStats.pct(riskStats.medium)}%)
                </strong>
              </div>
              <div className="rounded-xl bg-red-50 p-2.5">
                <span className="block text-red-700">Rủi ro cao (≥ 50đ)</span>
                <strong className="text-sm text-red-900">
                  {riskStats.high} ({riskStats.pct(riskStats.high)}%)
                </strong>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-teal-100 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-[#134E4A]">
                  Khu vực nhiều tin cảnh báo nhất
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Nhấn tên quận để lọc rà soát hoặc phân tích nhanh qua Chatbot BI.
                </p>
              </div>
              <button
                type="button"
                onClick={() => onAskChatbot('Thống kê số tin rủi ro cao theo từng quận', true)}
                className="inline-flex items-center gap-1 rounded-xl border border-teal-200 bg-teal-50 px-2.5 py-1.5 text-xs font-semibold text-[#0F766E] hover:bg-teal-100"
              >
                <Bot className="h-3.5 w-3.5" />
                Hỏi BI toàn thị trường
              </button>
            </div>

            {riskStats.topDistricts.length === 0 ? (
              <p className="mt-4 text-xs text-slate-500">Chưa ghi nhận quận có tin cảnh báo.</p>
            ) : (
              <div className="mt-3 space-y-2">
                {riskStats.topDistricts.map((d) => (
                  <div
                    key={d.district}
                    className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50/70 px-3 py-2 text-xs"
                  >
                    <button
                      type="button"
                      onClick={() => onFilterDistrictInAnomalies(d.district)}
                      className="font-semibold text-[#134E4A] hover:text-[#0F766E] hover:underline"
                    >
                      {d.district}
                    </button>
                    <div className="flex items-center gap-2">
                      <span className="rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-bold text-red-700">
                        {d.highCount} cao
                      </span>
                      <span className="text-slate-500">{d.count} cảnh báo</span>
                      <button
                        type="button"
                        onClick={() =>
                          onAskChatbot(
                            `Phân tích các tin đăng rủi ro cao và giá bất thường tại ${d.district}`,
                            true
                          )
                        }
                        title={`Hỏi Chatbot BI về ${d.district}`}
                        className="rounded-lg border border-slate-200 bg-white p-1 text-[#0F766E] hover:bg-teal-50"
                      >
                        <Bot className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      )}

      {/* Thanh chuyển đổi BI Trực tiếp vs Apache Superset */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-teal-100 bg-white p-3.5 shadow-xs">
        <div className="flex rounded-xl bg-slate-100 p-1">
          <button
            type="button"
            onClick={() => setBiSubTab('live')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-all sm:text-sm ${
              biSubTab === 'live'
                ? 'bg-white text-[#0F766E] shadow-xs'
                : 'text-[#475569] hover:text-[#134E4A]'
            }`}
          >
            <TrendingUp className="h-4 w-4" />
            Thị trường BI (3 Nhóm Insight)
          </button>
          <button
            type="button"
            onClick={() => setBiSubTab('superset')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-all sm:text-sm ${
              biSubTab === 'superset'
                ? 'bg-white text-[#0F766E] shadow-xs'
                : 'text-[#475569] hover:text-[#134E4A]'
            }`}
          >
            <LayoutDashboard className="h-4 w-4" />
            Apache Superset Embedded
          </button>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onReloadBi}
            disabled={isBiLoading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-[#134E4A] hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isBiLoading ? 'animate-spin' : ''}`} />
            Làm mới BI
          </button>
          <a
            href={supersetUrl || DEFAULT_SUPERSET_HOME}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 bg-teal-50/70 px-3 py-2 text-xs font-semibold text-[#0F766E] hover:bg-teal-100"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Mở Superset
          </a>
        </div>
      </div>

      {biSubTab === 'live' ? (
        <MarketBICharts biData={biData} isLoading={isBiLoading} errorMsg={biError} />
      ) : (
        <div className="space-y-4">
          <form
            onSubmit={handleSaveSupersetUrl}
            className="flex flex-col gap-2 rounded-2xl border border-teal-100 bg-white p-4 shadow-xs sm:flex-row sm:items-center"
          >
            <label htmlFor="admin-superset-url" className="text-xs font-semibold text-[#134E4A] shrink-0">
              URL Superset Dashboard:
            </label>
            <input
              id="admin-superset-url"
              type="url"
              value={supersetDraft}
              onChange={(e) => setSupersetDraft(e.target.value)}
              placeholder={DEFAULT_SUPERSET_DASHBOARD_URL}
              className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-700 outline-none focus:border-[#0F766E] sm:text-sm"
            />
            <div className="flex items-center gap-2">
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#134E4A]"
              >
                {urlSaved ? <Check className="h-3.5 w-3.5" /> : null}
                {urlSaved ? 'Đã lưu' : 'Áp dụng URL'}
              </button>
              <button
                type="button"
                onClick={handleResetSupersetUrl}
                title="Khôi phục URL mặc định"
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Mặc định
              </button>
            </div>
          </form>

          {supersetUrl ? (
            <div className="overflow-hidden rounded-2xl border border-teal-200 bg-white shadow-sm">
              <iframe
                src={supersetUrl}
                title="Apache Superset BI Dashboard (Admin)"
                className="h-[74vh] w-full border-0"
                allowFullScreen
              />
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
