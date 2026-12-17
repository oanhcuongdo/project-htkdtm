import { useMemo } from 'react';
import {
  AlertTriangle,
  BarChart3,
  Building2,
  ShieldAlert,
} from 'lucide-react';

/**
 * Tab Tổng quan vận hành dành cho Quản trị viên trong Admin Dashboard.
 */
export function AdminMarketOverviewPanel({
  biData,
  anomaliesData,
  pendingReportsCount,
  onNavigateTab,
  onFilterDistrictInAnomalies,
}) {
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
            {biData ? `${biData.total_districts} quận/huyện Hà Nội` : 'Đang tải số liệu'}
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
            <div>
              <h2 className="text-sm font-bold text-[#134E4A]">
                Khu vực nhiều tin cảnh báo nhất
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Nhấn tên quận để lọc nhanh danh sách tin cần rà soát.
              </p>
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
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
