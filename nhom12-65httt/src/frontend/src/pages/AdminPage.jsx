import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  BarChart3,
  Bot,
  CheckCircle2,
  Clock,
  ExternalLink,
  Eye,
  EyeOff,
  FileSpreadsheet,
  Filter,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { AdminMarketOverviewPanel } from '../components/admin/AdminMarketOverviewPanel';
import { ChatbotWorkspace } from '../components/chat/ChatbotWorkspace';
import { useSession } from '../contexts/SessionContext';
import {
  exportMarketAnomaliesCsv,
  fetchMarketAnomalies,
  recalculateMarketAnomalies,
  updateAdminListingStatus,
} from '../services/anomalyService';
import { fetchMarketBIOverview } from '../services/biService';
import { fetchAdminReports, updateAdminReportStatus } from '../services/reportService';
import { formatExactVND } from '../utils/formatters';

const STATUS_TABS = [
  { key: '', label: 'Tất cả' },
  { key: 'pending', label: 'Chờ xử lý' },
  { key: 'reviewed', label: 'Đang xem xét' },
  { key: 'resolved', label: 'Đã giải quyết' },
  { key: 'dismissed', label: 'Đã bác bỏ' },
];

const VALID_MAIN_TABS = new Set(['overview', 'reports', 'anomalies', 'chatbot']);

export function AdminPage() {
  const { user, isAdmin } = useSession();
  const [searchParams, setSearchParams] = useSearchParams();
  const rawTab = searchParams.get('tab');
  const activeMainTab = VALID_MAIN_TABS.has(rawTab) ? rawTab : 'overview';

  const setActiveMainTab = useCallback(
    (nextTab) => {
      setSearchParams(
        (prev) => {
          const updated = new URLSearchParams(prev);
          updated.set('tab', nextTab);
          return updated;
        },
        { replace: true }
      );
    },
    [setSearchParams]
  );

  // State Báo cáo vi phạm
  const [reports, setReports] = useState([]);
  const [pendingReportsCount, setPendingReportsCount] = useState(0);
  const [reportStatusFilter, setReportStatusFilter] = useState('pending');
  const [reportSearch, setReportSearch] = useState('');
  const [isReportsLoading, setIsReportsLoading] = useState(false);
  const [actionLoadingId, setActionLoadingId] = useState(null);

  // State Rủi ro & Bất thường (Anomalies)
  const [anomaliesData, setAnomaliesData] = useState(null);
  const [minRiskScore, setMinRiskScore] = useState(25);
  const [anomalySearch, setAnomalySearch] = useState('');
  const [anomalySort, setAnomalySort] = useState('risk_score_desc');
  const [isAnomaliesLoading, setIsAnomaliesLoading] = useState(false);
  const [isRecalculating, setIsRecalculating] = useState(false);
  const [isExportingCsv, setIsExportingCsv] = useState(false);
  const [togglingFactId, setTogglingFactId] = useState(null);

  // State Thị trường BI & Chatbot
  const [biData, setBiData] = useState(null);
  const [isBiLoading, setIsBiLoading] = useState(false);
  const [biError, setBiError] = useState('');
  const [chatbotPrompt, setChatbotPrompt] = useState(null);

  const [feedbackMsg, setFeedbackMsg] = useState(null);

  const loadReports = useCallback(
    async (status = reportStatusFilter) => {
      setIsReportsLoading(true);
      try {
        const [filtered, pendingOnly] = await Promise.all([
          fetchAdminReports(status || undefined),
          status === 'pending' ? Promise.resolve(null) : fetchAdminReports('pending'),
        ]);
        const list = filtered || [];
        setReports(list);
        setPendingReportsCount(status === 'pending' ? list.length : (pendingOnly || []).length);
      } catch (err) {
        console.error('Không thể tải báo cáo vi phạm:', err);
      } finally {
        setIsReportsLoading(false);
      }
    },
    [reportStatusFilter]
  );

  const loadAnomalies = useCallback(
    async (score = minRiskScore) => {
      setIsAnomaliesLoading(true);
      try {
        const data = await fetchMarketAnomalies({ minRiskScore: score, limit: 100 });
        setAnomaliesData(data);
      } catch (err) {
        console.error('Không thể tải dữ liệu bất thường:', err);
      } finally {
        setIsAnomaliesLoading(false);
      }
    },
    [minRiskScore]
  );

  const loadBiOverview = useCallback(async () => {
    setIsBiLoading(true);
    setBiError('');
    try {
      const data = await fetchMarketBIOverview();
      setBiData(data);
    } catch (err) {
      setBiError(err?.response?.data?.detail || 'Không thể tải dữ liệu phân tích thị trường.');
    } finally {
      setIsBiLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!isAdmin) return;
    loadReports(reportStatusFilter);
  }, [isAdmin, reportStatusFilter, loadReports]);

  useEffect(() => {
    if (!isAdmin) return;
    loadAnomalies(minRiskScore);
  }, [isAdmin, minRiskScore, loadAnomalies]);

  useEffect(() => {
    if (!isAdmin) return;
    loadBiOverview();
  }, [isAdmin, loadBiOverview]);

  const handleAskChatbot = useCallback(
    (text, autoSend = true) => {
      setChatbotPrompt({ id: `${Date.now()}_${Math.random()}`, text, autoSend });
      setActiveMainTab('chatbot');
    },
    [setActiveMainTab]
  );

  const handleFilterDistrictInAnomalies = useCallback(
    (district) => {
      setAnomalySearch(district);
      setActiveMainTab('anomalies');
    },
    [setActiveMainTab]
  );

  // Xử lý báo cáo
  const handleUpdateReport = async (reportId, newStatus, deactivateListing = false) => {
    setActionLoadingId(reportId);
    setFeedbackMsg(null);
    try {
      await updateAdminReportStatus(reportId, {
        status: newStatus,
        deactivateListing,
      });
      setFeedbackMsg({
        type: 'success',
        text: deactivateListing
          ? 'Đã duyệt báo cáo và ẩn tin đăng vi phạm khỏi thị trường!'
          : newStatus === 'reviewed'
          ? 'Đã chuyển báo cáo sang trạng thái Đang xem xét.'
          : `Đã cập nhật trạng thái báo cáo thành "${newStatus}".`,
      });
      loadReports(reportStatusFilter);
    } catch (err) {
      setFeedbackMsg({
        type: 'error',
        text: err?.response?.data?.detail || 'Không thể cập nhật báo cáo.',
      });
    } finally {
      setActionLoadingId(null);
    }
  };

  // Kích hoạt tính lại Anomaly
  const handleRecalculateAnomalies = async () => {
    setIsRecalculating(true);
    setFeedbackMsg(null);
    try {
      const res = await recalculateMarketAnomalies();
      setFeedbackMsg({
        type: 'success',
        text: res.message || 'Đã cập nhật xong toàn bộ chỉ số bất thường.',
      });
      loadAnomalies(minRiskScore);
    } catch (err) {
      setFeedbackMsg({
        type: 'error',
        text: err?.response?.data?.detail || 'Không thể chạy lại quy trình tính toán.',
      });
    } finally {
      setIsRecalculating(false);
    }
  };

  // Xuất CSV danh sách tin bất thường
  const handleExportAnomaliesCsv = async () => {
    setIsExportingCsv(true);
    setFeedbackMsg(null);
    try {
      await exportMarketAnomaliesCsv({ minRiskScore, limit: 200 });
      setFeedbackMsg({
        type: 'success',
        text: 'Đã tải xuống báo cáo danh sách tin bất thường (.csv).',
      });
    } catch (err) {
      setFeedbackMsg({
        type: 'error',
        text: err?.response?.data?.detail || 'Không thể xuất file CSV.',
      });
    } finally {
      setIsExportingCsv(false);
    }
  };

  // Ẩn / Khôi phục tin đăng trực tiếp từ bảng rà soát bất thường
  const handleToggleListingStatus = async (factId, nextActive) => {
    setTogglingFactId(factId);
    setFeedbackMsg(null);
    try {
      const res = await updateAdminListingStatus(factId, nextActive);
      setAnomaliesData((prev) => {
        if (!prev?.items) return prev;
        return {
          ...prev,
          items: prev.items.map((it) =>
            it.fact_id === factId ? { ...it, is_active: res.is_active } : it
          ),
        };
      });
      setFeedbackMsg({
        type: 'success',
        text: res.message,
      });
    } catch (err) {
      setFeedbackMsg({
        type: 'error',
        text: err?.response?.data?.detail || 'Không thể cập nhật trạng thái tin đăng.',
      });
    } finally {
      setTogglingFactId(null);
    }
  };

  const filteredReports = useMemo(() => {
    const q = reportSearch.trim().toLowerCase();
    if (!q) return reports;
    return reports.filter((rep) =>
      [rep.listing_title, rep.reason, rep.description, rep.fact_id]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(q))
    );
  }, [reports, reportSearch]);

  const filteredAnomalies = useMemo(() => {
    const items = anomaliesData?.items || [];
    const q = anomalySearch.trim().toLowerCase();
    const matched = q
      ? items.filter((item) =>
          [item.title, item.district, item.type_name, ...(item.risk_flags || [])]
            .filter(Boolean)
            .some((v) => String(v).toLowerCase().includes(q))
        )
      : [...items];

    matched.sort((a, b) => {
      if (anomalySort === 'report_count_desc') {
        return (b.report_count || 0) - (a.report_count || 0) || (b.risk_score || 0) - (a.risk_score || 0);
      }
      if (anomalySort === 'completeness_asc') {
        return (a.completeness_score || 0) - (b.completeness_score || 0);
      }
      return (b.risk_score || 0) - (a.risk_score || 0);
    });
    return matched;
  }, [anomaliesData, anomalySearch, anomalySort]);

  if (!isAdmin) {
    return (
      <section className="mx-auto max-w-2xl rounded-2xl border border-red-200 bg-white p-8 text-center shadow-xs">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-red-50 text-red-600">
          <ShieldAlert className="h-8 w-8" />
        </div>
        <h1 className="mt-4 text-xl font-bold text-[#134E4A]">Yêu cầu Quyền Quản trị viên</h1>
        <p className="mt-2 text-sm text-[#475569]">
          Trang này dành riêng cho tài khoản Quản trị viên (Admin) để xem Thị trường BI, xử lý báo cáo vi phạm, rà soát tin ảo và truy vấn Chatbot BI.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link
            to="/login"
            state={{ from: '/admin' }}
            className="inline-flex items-center rounded-xl bg-[#0F766E] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#134E4A]"
          >
            Đăng nhập tài khoản Admin
          </Link>
          <Link
            to="/"
            className="inline-flex items-center rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-[#134E4A] transition-colors hover:bg-slate-50"
          >
            Về Trang chủ
          </Link>
        </div>
      </section>
    );
  }

  const mainTabs = [
    { id: 'overview', label: 'Tổng quan & BI', icon: BarChart3 },
    { id: 'reports', label: 'Báo cáo vi phạm', icon: AlertTriangle, badge: pendingReportsCount },
    {
      id: 'anomalies',
      label: 'Rà soát Bất thường',
      icon: ShieldCheck,
      badge: anomaliesData?.summary?.high_risk_count || 0,
    },
    { id: 'chatbot', label: 'Chatbot BI', icon: Bot },
  ];

  return (
    <div className="space-y-5">
      {/* Header Quản trị */}
      <div className="flex flex-col gap-4 rounded-2xl border border-teal-100 bg-white p-5 shadow-xs lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F766E] text-white">
              <ShieldAlert className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-xl font-bold text-[#134E4A]">
                Trung tâm Điều hành Quản trị &amp; BI
              </h1>
              <p className="text-xs text-[#475569] sm:text-sm">
                Quản trị viên: <strong className="text-[#0F766E]">{user?.full_name || user?.email}</strong> · Giám sát thị trường, kiểm duyệt &amp; Text-to-SQL
              </p>
            </div>
          </div>
        </div>

        {/* 4 Tab phân khu */}
        <div className="flex flex-wrap gap-1 rounded-xl bg-slate-100 p-1">
          {mainTabs.map((tab) => {
            const Icon = tab.icon;
            const active = activeMainTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveMainTab(tab.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-all sm:text-sm ${
                  active
                    ? 'bg-white text-[#0F766E] shadow-xs'
                    : 'text-[#475569] hover:text-[#134E4A]'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{tab.label}</span>
                {tab.badge > 0 && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold leading-none ${
                      active
                        ? 'bg-teal-100 text-[#0F766E]'
                        : tab.id === 'reports'
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-red-100 text-red-700'
                    }`}
                  >
                    {tab.badge}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Thông báo phản hồi */}
      {feedbackMsg && (
        <div
          role="status"
          className={`rounded-xl border px-4 py-3 text-xs sm:text-sm ${
            feedbackMsg.type === 'success'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-red-200 bg-red-50 text-red-800'
          }`}
        >
          {feedbackMsg.text}
        </div>
      )}

      {/* TAB 1: TỔNG QUAN & THỊ TRƯỜNG BI */}
      {activeMainTab === 'overview' && (
        <AdminMarketOverviewPanel
          biData={biData}
          isBiLoading={isBiLoading}
          biError={biError}
          onReloadBi={loadBiOverview}
          anomaliesData={anomaliesData}
          pendingReportsCount={pendingReportsCount}
          onNavigateTab={setActiveMainTab}
          onFilterDistrictInAnomalies={handleFilterDistrictInAnomalies}
          onAskChatbot={handleAskChatbot}
        />
      )}

      {/* TAB 2: BÁO CÁO VI PHẠM */}
      {activeMainTab === 'reports' && (
        <div className="space-y-4">
          {/* Bộ lọc trạng thái & tìm kiếm */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 flex items-center gap-1 text-xs font-semibold text-[#475569]">
                <Filter className="h-3.5 w-3.5" /> Trạng thái:
              </span>
              {STATUS_TABS.map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setReportStatusFilter(tab.key)}
                  className={`rounded-lg px-3 py-1 text-xs font-medium transition-colors ${
                    reportStatusFilter === tab.key
                      ? 'bg-[#0F766E] text-white shadow-xs'
                      : 'bg-slate-100 text-[#475569] hover:bg-slate-200'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={reportSearch}
                  onChange={(e) => setReportSearch(e.target.value)}
                  placeholder="Tìm tin hoặc lý do..."
                  className="h-8 rounded-lg border border-slate-200 bg-white pr-3 pl-8 text-xs text-slate-700 outline-none focus:border-[#0F766E]"
                />
              </div>
              <button
                type="button"
                onClick={() => loadReports(reportStatusFilter)}
                disabled={isReportsLoading}
                className="inline-flex h-8 items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-[#134E4A] transition-colors hover:bg-slate-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${isReportsLoading ? 'animate-spin' : ''}`} />
                Làm mới
              </button>
            </div>
          </div>

          {/* Danh sách báo cáo */}
          <div className="overflow-hidden rounded-2xl border border-teal-100 bg-white shadow-xs">
            {isReportsLoading ? (
              <div className="p-8 text-center text-sm text-[#475569]">
                <div className="inline-block h-6 w-6 animate-spin rounded-full border-2 border-[#0F766E] border-t-transparent" />
                <p className="mt-2">Đang tải danh sách báo cáo...</p>
              </div>
            ) : filteredReports.length === 0 ? (
              <div className="p-8 text-center text-sm text-[#475569]">
                Không có báo cáo nào phù hợp với bộ lọc hiện tại.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs sm:text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50/80 text-[#134E4A]">
                    <tr>
                      <th className="px-4 py-3 font-semibold">ID / Ngày gửi</th>
                      <th className="px-4 py-3 font-semibold">Tin đăng liên quan</th>
                      <th className="px-4 py-3 font-semibold">Lý do &amp; Mô tả</th>
                      <th className="px-4 py-3 font-semibold">Trạng thái</th>
                      <th className="px-4 py-3 text-right font-semibold">Thao tác duyệt</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredReports.map((rep) => {
                      const isPending = rep.status === 'pending';
                      const isReviewed = rep.status === 'reviewed';
                      const canResolve = isPending || isReviewed;
                      const isLoadingAction = actionLoadingId === rep.report_id;

                      return (
                        <tr key={rep.report_id} className="transition-colors hover:bg-slate-50/60">
                          <td className="whitespace-nowrap px-4 py-3 text-slate-500">
                            <span className="font-mono font-medium text-slate-700">#{rep.report_id}</span>
                            <div className="text-[11px] text-slate-400">
                              {rep.created_at ? new Date(rep.created_at).toLocaleString('vi-VN') : '—'}
                            </div>
                          </td>

                          <td className="max-w-xs px-4 py-3">
                            <Link
                              to={`/listings/${rep.fact_id}`}
                              className="line-clamp-1 font-medium text-[#0F766E] hover:underline"
                              title={rep.listing_title || rep.fact_id}
                            >
                              {rep.listing_title || `Phòng trọ (${rep.fact_id.slice(0, 8)}...)`}
                            </Link>
                            {rep.listing_url && (
                              <a
                                href={rep.listing_url}
                                target="_blank"
                                rel="noreferrer"
                                className="mt-0.5 inline-flex items-center gap-0.5 text-[11px] text-slate-400 hover:text-slate-600"
                              >
                                Link nguồn gốc <ExternalLink className="h-2.5 w-2.5" />
                              </a>
                            )}
                          </td>

                          <td className="max-w-sm px-4 py-3">
                            <span className="inline-block rounded border border-red-200 bg-red-50 px-2 py-0.5 text-xs font-semibold text-red-700">
                              {rep.reason}
                            </span>
                            {rep.description && (
                              <p className="mt-1 line-clamp-2 text-xs italic text-slate-600">
                                &ldquo;{rep.description}&rdquo;
                              </p>
                            )}
                          </td>

                          <td className="whitespace-nowrap px-4 py-3">
                            <span
                              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                rep.status === 'pending'
                                  ? 'bg-amber-100 text-amber-800'
                                  : rep.status === 'reviewed'
                                  ? 'bg-sky-100 text-sky-800'
                                  : rep.status === 'resolved'
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : 'bg-slate-100 text-slate-600'
                              }`}
                            >
                              {rep.status === 'pending' && <Clock className="h-3 w-3" />}
                              {rep.status === 'resolved' && <CheckCircle2 className="h-3 w-3" />}
                              {rep.status === 'dismissed' && <XCircle className="h-3 w-3" />}
                              {rep.status === 'pending'
                                ? 'Chờ duyệt'
                                : rep.status === 'reviewed'
                                ? 'Đang xem xét'
                                : rep.status === 'resolved'
                                ? 'Đã ẩn tin'
                                : 'Đã bác bỏ'}
                            </span>
                          </td>

                          <td className="whitespace-nowrap px-4 py-3 text-right">
                            <div className="flex flex-wrap items-center justify-end gap-1.5">
                              {isPending && (
                                <button
                                  type="button"
                                  disabled={isLoadingAction}
                                  onClick={() => handleUpdateReport(rep.report_id, 'reviewed', false)}
                                  className="inline-flex items-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2 py-1 text-xs font-medium text-sky-800 transition-colors hover:bg-sky-100 disabled:opacity-50"
                                  title="Đánh dấu đang xác minh báo cáo"
                                >
                                  Xem xét
                                </button>
                              )}

                              {canResolve && (
                                <button
                                  type="button"
                                  disabled={isLoadingAction}
                                  onClick={() => handleUpdateReport(rep.report_id, 'resolved', true)}
                                  className="inline-flex items-center gap-1 rounded-lg bg-red-600 px-2.5 py-1 text-xs font-semibold text-white transition-colors hover:bg-red-700 disabled:opacity-50"
                                  title="Duyệt báo cáo và ẩn tin đăng khỏi website"
                                >
                                  <EyeOff className="h-3.5 w-3.5" /> Ẩn tin vi phạm
                                </button>
                              )}

                              {canResolve && (
                                <button
                                  type="button"
                                  disabled={isLoadingAction}
                                  onClick={() => handleUpdateReport(rep.report_id, 'dismissed', false)}
                                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50 disabled:opacity-50"
                                  title="Báo cáo không chính xác, giữ nguyên tin"
                                >
                                  Bác bỏ
                                </button>
                              )}

                              <button
                                type="button"
                                onClick={() =>
                                  handleAskChatbot(
                                    `Kiểm tra thông tin rủi ro và số lượt báo cáo của tin đăng "${rep.listing_title || rep.fact_id}"`,
                                    true
                                  )
                                }
                                title="Phân tích tin này bằng Chatbot BI"
                                className="inline-flex items-center gap-1 rounded-lg border border-teal-200 bg-teal-50/70 px-2 py-1 text-xs font-medium text-[#0F766E] hover:bg-teal-100"
                              >
                                <Bot className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: RÀ SOÁT BẤT THƯỜNG & TIN ẢO (ANOMALIES) */}
      {activeMainTab === 'anomalies' && (
        <div className="space-y-4">
          {anomaliesData?.summary && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4">
              <div className="rounded-xl border border-teal-100 bg-white p-4 shadow-xs">
                <p className="text-xs text-[#475569]">Tổng tin rà soát</p>
                <p className="mt-1 text-2xl font-bold text-[#134E4A]">
                  {anomaliesData.summary.total_listings}
                </p>
              </div>

              <div className="rounded-xl border border-red-200 bg-red-50/50 p-4 shadow-xs">
                <p className="text-xs font-medium text-red-600">Rủi ro cao (≥ 50đ)</p>
                <p className="mt-1 text-2xl font-bold text-red-700">
                  {anomaliesData.summary.high_risk_count}
                </p>
              </div>

              <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4 shadow-xs">
                <p className="text-xs font-medium text-amber-700">Rủi ro trung bình (25-49đ)</p>
                <p className="mt-1 text-2xl font-bold text-amber-800">
                  {anomaliesData.summary.medium_risk_count}
                </p>
              </div>

              <div className="rounded-xl border border-teal-100 bg-white p-4 shadow-xs">
                <p className="text-xs text-[#475569]">Độ đầy đủ thông tin TB</p>
                <p className="mt-1 text-2xl font-bold text-[#0F766E]">
                  {anomaliesData.summary.avg_completeness_score}
                  <span className="text-xs font-normal text-slate-500"> /100</span>
                </p>
              </div>
            </div>
          )}

          {/* Action & Filter Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Ngưỡng điểm rủi ro"
                value={minRiskScore}
                onChange={(e) => setMinRiskScore(Number(e.target.value))}
                className="h-8 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-[#134E4A] focus:border-[#0F766E] focus:outline-none"
              >
                <option value={50}>Chỉ rủi ro cao (≥ 50đ)</option>
                <option value={25}>Trung bình &amp; cao (≥ 25đ)</option>
                <option value={0}>Tất cả các tin (≥ 0đ)</option>
              </select>

              <select
                aria-label="Sắp xếp tin bất thường"
                value={anomalySort}
                onChange={(e) => setAnomalySort(e.target.value)}
                className="h-8 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-[#134E4A] focus:border-[#0F766E] focus:outline-none"
              >
                <option value="risk_score_desc">Điểm rủi ro cao nhất</option>
                <option value="report_count_desc">Nhiều báo cáo nhất</option>
                <option value="completeness_asc">Thiếu thông tin nhất</option>
              </select>

              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={anomalySearch}
                  onChange={(e) => setAnomalySearch(e.target.value)}
                  placeholder="Lọc quận, tiêu đề, cờ..."
                  className="h-8 rounded-lg border border-slate-200 bg-white pr-3 pl-8 text-xs text-slate-700 outline-none focus:border-[#0F766E]"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={isExportingCsv}
                onClick={handleExportAnomaliesCsv}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-teal-200 bg-teal-50/70 px-3 text-xs font-semibold text-[#0F766E] transition-colors hover:bg-teal-100 disabled:opacity-50"
              >
                <FileSpreadsheet className="h-3.5 w-3.5" />
                {isExportingCsv ? 'Đang xuất...' : 'Xuất CSV'}
              </button>
              <button
                type="button"
                disabled={isRecalculating}
                onClick={handleRecalculateAnomalies}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#0F766E] px-3.5 text-xs font-semibold text-white transition-colors hover:bg-[#134E4A] disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${isRecalculating ? 'animate-spin' : ''}`} />
                {isRecalculating ? 'Đang tính toán lại...' : 'Quét & Tính lại chỉ số'}
              </button>
            </div>
          </div>

          {/* Danh sách tin có dấu hiệu bất thường */}
          <div className="overflow-hidden rounded-2xl border border-teal-100 bg-white shadow-xs">
            {isAnomaliesLoading ? (
              <div className="p-8 text-center text-sm text-[#475569]">
                <div className="inline-block h-6 w-6 animate-spin rounded-full border-2 border-[#0F766E] border-t-transparent" />
                <p className="mt-2">Đang rà soát và tải dữ liệu bất thường...</p>
              </div>
            ) : filteredAnomalies.length === 0 ? (
              <div className="p-8 text-center text-sm text-[#475569]">
                Không phát hiện tin đăng nào phù hợp bộ lọc hiện tại.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs sm:text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50/80 text-[#134E4A]">
                    <tr>
                      <th className="px-4 py-3 font-semibold">Điểm rủi ro</th>
                      <th className="px-4 py-3 font-semibold">Tin đăng</th>
                      <th className="px-4 py-3 font-semibold">Giá &amp; Diện tích</th>
                      <th className="px-4 py-3 font-semibold">Chênh lệch khu vực</th>
                      <th className="px-4 py-3 font-semibold">Dấu hiệu bất thường (Flags)</th>
                      <th className="px-4 py-3 text-right font-semibold">Trạng thái &amp; Xử lý</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredAnomalies.map((item) => (
                      <tr key={item.fact_id} className="transition-colors hover:bg-slate-50/60">
                        <td className="whitespace-nowrap px-4 py-3">
                          <div
                            className={`inline-flex items-center gap-1 rounded-xl px-2.5 py-1 text-xs font-bold ${
                              item.risk_level === 'high'
                                ? 'border border-red-200 bg-red-100 text-red-700'
                                : item.risk_level === 'medium'
                                ? 'border border-amber-200 bg-amber-100 text-amber-800'
                                : 'bg-emerald-100 text-emerald-800'
                            }`}
                          >
                            <AlertTriangle className="h-3.5 w-3.5" />
                            {item.risk_score}đ
                          </div>
                          <div className="mt-0.5 text-[10px] text-slate-400">
                            Độ đầy đủ: {item.completeness_score}/100
                          </div>
                        </td>

                        <td className="max-w-xs px-4 py-3">
                          <Link
                            to={`/listings/${item.fact_id}`}
                            className="line-clamp-1 font-medium text-[#0F766E] hover:underline"
                            title={item.title}
                          >
                            {item.title}
                          </Link>
                          <div className="mt-0.5 text-[11px] text-slate-500">
                            {item.district || 'Hà Nội'} · {item.type_name || 'Phòng trọ'}
                          </div>
                        </td>

                        <td className="whitespace-nowrap px-4 py-3">
                          <span className="font-semibold text-slate-800">
                            {formatExactVND(item.price)}
                          </span>
                          <div className="text-[11px] text-slate-500">
                            {item.area ? `${item.area} m²` : 'Chưa rõ diện tích'}
                          </div>
                        </td>

                        <td className="whitespace-nowrap px-4 py-3">
                          <span
                            className={`font-semibold ${
                              item.price_diff_rate <= -30
                                ? 'text-red-600'
                                : item.price_diff_rate >= 50
                                ? 'text-amber-600'
                                : 'text-slate-600'
                            }`}
                          >
                            {item.price_diff_rate > 0 ? `+${item.price_diff_rate}%` : `${item.price_diff_rate}%`}
                          </span>
                          <div className="text-[10px] text-slate-400">so với cùng quận</div>
                        </td>

                        <td className="max-w-sm px-4 py-3">
                          <div className="flex flex-wrap gap-1">
                            {item.risk_flags && item.risk_flags.length > 0 ? (
                              item.risk_flags.map((flag, idx) => (
                                <span
                                  key={idx}
                                  className="rounded border border-red-100 bg-red-50 px-1.5 py-0.5 text-[10px] font-medium text-red-700"
                                >
                                  {flag}
                                </span>
                              ))
                            ) : (
                              <span className="text-xs text-slate-400">Không có cảnh báo</span>
                            )}
                            {item.report_count > 0 && (
                              <span className="rounded border border-purple-200 bg-purple-50 px-1.5 py-0.5 text-[10px] font-bold text-purple-700">
                                {item.report_count} báo cáo vi phạm
                              </span>
                            )}
                          </div>
                        </td>

                        <td className="whitespace-nowrap px-4 py-3 text-right">
                          <div className="flex flex-col items-end gap-1.5">
                            <span
                              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                item.is_active
                                  ? 'border border-emerald-200 bg-emerald-50 text-emerald-700'
                                  : 'border border-slate-200 bg-slate-100 text-slate-600'
                              }`}
                            >
                              {item.is_active ? 'Đang hiển thị' : 'Đã ẩn'}
                            </span>
                            <div className="flex items-center gap-1">
                              <button
                                type="button"
                                onClick={() =>
                                  handleAskChatbot(
                                    `Thống kê các tin rủi ro cao tại ${item.district || 'Hà Nội'} và lý do bất thường`,
                                    true
                                  )
                                }
                                title="Hỏi Chatbot BI về khu vực này"
                                className="inline-flex items-center rounded-lg border border-teal-200 bg-teal-50/70 p-1 text-[#0F766E] hover:bg-teal-100"
                              >
                                <Bot className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                disabled={togglingFactId === item.fact_id}
                                onClick={() => handleToggleListingStatus(item.fact_id, !item.is_active)}
                                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-semibold transition-colors disabled:opacity-50 ${
                                  item.is_active
                                    ? 'border border-red-200 bg-red-50 text-red-700 hover:bg-red-100'
                                    : 'border border-teal-200 bg-teal-50 text-[#0F766E] hover:bg-teal-100'
                                }`}
                              >
                                {item.is_active ? (
                                  <>
                                    <EyeOff className="h-3 w-3" />
                                    {togglingFactId === item.fact_id ? 'Đang xử lý...' : 'Ẩn tin'}
                                  </>
                                ) : (
                                  <>
                                    <Eye className="h-3 w-3" />
                                    {togglingFactId === item.fact_id ? 'Đang xử lý...' : 'Khôi phục'}
                                  </>
                                )}
                              </button>
                            </div>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 4: CHATBOT BI (ADMIN) */}
      {activeMainTab === 'chatbot' && (
        <ChatbotWorkspace mode="embedded" externalPrompt={chatbotPrompt} />
      )}
    </div>
  );
}
