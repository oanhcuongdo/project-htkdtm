import { useEffect, useState } from 'react';
import {
  BarChart3,
  Bot,
  ExternalLink,
  LayoutDashboard,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  DEFAULT_SUPERSET_HOME,
  getEffectiveSupersetUrl,
  MarketBICharts,
} from '../components/bi/MarketBICharts';
import { useSession } from '../contexts/SessionContext';
import { fetchMarketBIOverview } from '../services/biService';

export function AnalyticsPage() {
  const { isAdmin } = useSession();
  const [activeTab, setActiveTab] = useState('live');
  const [biData, setBiData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const supersetUrl = getEffectiveSupersetUrl();

  const loadOverview = async () => {
    setIsLoading(true);
    setErrorMsg('');
    try {
      const data = await fetchMarketBIOverview();
      setBiData(data);
    } catch (err) {
      setErrorMsg(err?.response?.data?.detail || 'Không thể tải dữ liệu phân tích thị trường.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadOverview();
  }, []);

  return (
    <div className="space-y-6">
      {/* Header + Tabs chuyển đổi */}
      <div className="flex flex-col gap-4 rounded-2xl border border-teal-100 bg-white p-5 shadow-xs sm:p-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F766E] text-white">
              <BarChart3 className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-xl font-bold text-[#134E4A]">
                Dashboard Phân Tích Thị Trường Nhà Thuê (BI)
              </h1>
              <p className="text-xs text-[#475569] sm:text-sm">
                Trực quan hóa Star Schema trên Supabase &amp; Apache Superset · Nhóm 12 (65HTTT)
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setActiveTab('live')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-all sm:text-sm ${
                activeTab === 'live'
                  ? 'bg-white text-[#0F766E] shadow-xs'
                  : 'text-[#475569] hover:text-[#134E4A]'
              }`}
            >
              <TrendingUp className="h-4 w-4" />
              BI Trực tiếp (3 Nhóm Insight)
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('superset')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-all sm:text-sm ${
                activeTab === 'superset'
                  ? 'bg-white text-[#0F766E] shadow-xs'
                  : 'text-[#475569] hover:text-[#134E4A]'
              }`}
            >
              <LayoutDashboard className="h-4 w-4" />
              Apache Superset Embedded
            </button>
          </div>

          <a
            href={supersetUrl || DEFAULT_SUPERSET_HOME}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 bg-teal-50/70 px-3.5 py-2 text-xs font-semibold text-[#0F766E] transition-colors hover:bg-teal-100 sm:text-sm"
            title="Mở giao diện quản trị Apache Superset"
          >
            <ExternalLink className="h-4 w-4" />
            Mở Superset
          </a>
        </div>
      </div>

      {isAdmin && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-teal-200 bg-teal-50/70 px-4 py-3 text-xs sm:text-sm">
          <div className="flex items-center gap-2 font-medium text-[#134E4A]">
            <ShieldAlert className="h-4 w-4 shrink-0 text-[#0F766E]" />
            <span>Bạn đang ở chế độ Quản trị viên: mở không gian giám sát rủi ro &amp; phân tích SQL chuyên sâu.</span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/admin?tab=overview"
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#134E4A]"
            >
              <ShieldAlert className="h-3.5 w-3.5" />
              Trung tâm Quản trị BI
            </Link>
            <Link
              to="/admin?tab=chatbot"
              className="inline-flex items-center gap-1.5 rounded-xl border border-teal-300 bg-white px-3 py-1.5 text-xs font-semibold text-[#134E4A] hover:bg-teal-50"
            >
              <Bot className="h-3.5 w-3.5 text-[#0F766E]" />
              Chatbot BI (Admin)
            </Link>
          </div>
        </div>
      )}

      {/* TAB 1: LIVE BI INTERACTIVE (3 NHÓM INSIGHT) */}
      {activeTab === 'live' && (
        <MarketBICharts biData={biData} isLoading={isLoading} errorMsg={errorMsg} />
      )}

      {/* TAB 2: APACHE SUPERSET EMBEDDED */}
      {activeTab === 'superset' && (
        <div className="space-y-4">
          {supersetUrl ? (
            <div className="overflow-hidden rounded-2xl border border-teal-200 bg-white shadow-sm">
              <iframe
                src={supersetUrl}
                title="Apache Superset BI Dashboard"
                className="h-[78vh] w-full border-0"
                allowFullScreen
              />
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-teal-300 bg-white p-8 shadow-xs">
              <div className="mx-auto max-w-2xl space-y-4">
                <div className="flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-50 text-[#0F766E]">
                    <LayoutDashboard className="h-6 w-6" />
                  </div>
                  <div>
                    <h2 className="text-lg font-bold text-[#134E4A]">
                      Chưa cấu hình URL Apache Superset Dashboard
                    </h2>
                    <p className="text-xs text-[#475569] sm:text-sm">
                      Thực hiện 4 bước bên dưới để bật Docker Superset, kết nối Supabase và nhúng Dashboard vào đây.
                    </p>
                  </div>
                </div>

                <ol className="list-decimal space-y-2 pl-5 text-xs text-[#334155] sm:text-sm">
                  <li>
                    Khởi chạy Docker Superset từ thư mục gốc dự án:{' '}
                    <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-[#0F766E]">
                      docker compose -f superset/docker-compose.superset.yml up -d
                    </code>
                  </li>
                  <li>
                    Truy cập{' '}
                    <a
                      href={DEFAULT_SUPERSET_HOME}
                      target="_blank"
                      rel="noreferrer"
                      className="font-semibold text-[#0369A1] underline"
                    >
                      http://localhost:8088
                    </a>{' '}
                    (tài khoản mặc định: <code>admin</code> / <code>admin123</code>).
                  </li>
                  <li>
                    Kết nối PostgreSQL tới Supabase (Session Pooler) và tạo Dataset từ view{' '}
                    <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs">
                      public.view_rental_market_analytics
                    </code>
                    .
                  </li>
                  <li>
                    Tạo Dashboard, nhấn <strong>Publish</strong>, rồi cấu hình trong{' '}
                    <strong>Trung tâm Quản trị</strong> hoặc biến <code>VITE_SUPERSET_DASHBOARD_URL</code>.
                  </li>
                </ol>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
