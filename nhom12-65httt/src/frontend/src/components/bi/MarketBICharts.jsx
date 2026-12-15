import {
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import {
  Building2,
  Clock,
  Layers,
  RefreshCw,
  TrendingUp,
} from 'lucide-react';
import { formatExactVND } from '../../utils/formatters';

const PIE_COLORS = ['#0F766E', '#0369A1', '#D97706', '#7C3AED', '#E11D48', '#059669'];

export const DEFAULT_SUPERSET_DASHBOARD_URL = 'http://localhost:8088/superset/dashboard/1/?standalone=true';
export const DEFAULT_SUPERSET_HOME = 'http://localhost:8088';
export const SUPERSET_URL_STORAGE_KEY = 'smartrent_superset_dashboard_url';

export function getEffectiveSupersetUrl() {
  try {
    const saved = localStorage.getItem(SUPERSET_URL_STORAGE_KEY);
    if (saved && saved.trim()) return saved.trim();
  } catch {
    // Ignore storage read error
  }
  return (import.meta.env.VITE_SUPERSET_DASHBOARD_URL || DEFAULT_SUPERSET_DASHBOARD_URL).trim();
}

/**
 * Hiển thị bộ KPI & 3 nhóm biểu đồ Insight Thị trường nhà thuê (Star Schema BI).
 */
export function MarketBICharts({ biData, isLoading = false, errorMsg = '' }) {
  if (errorMsg) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        {errorMsg}
      </div>
    );
  }

  if (isLoading && !biData) {
    return (
      <div className="rounded-2xl border border-teal-100 bg-white p-12 text-center text-sm text-[#475569]">
        <RefreshCw className="mx-auto h-6 w-6 animate-spin text-[#0F766E]" />
        <p className="mt-2">Đang tổng hợp chỉ số thị trường từ Star Schema...</p>
      </div>
    );
  }

  if (!biData) return null;

  return (
    <div className="space-y-6">
      {/* KPI Summary Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4">
        <div className="rounded-2xl border border-teal-100 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-[#475569]">
            <span>Tổng nguồn cung active</span>
            <Building2 className="h-4 w-4 text-[#0F766E]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#134E4A]">
            {biData.total_active_listings.toLocaleString('vi-VN')}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-500">
            Phủ sóng {biData.total_districts} quận/huyện
          </p>
        </div>

        <div className="rounded-2xl border border-teal-100 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-[#475569]">
            <span>Giá thuê trung bình</span>
            <TrendingUp className="h-4 w-4 text-[#0369A1]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#0369A1]">
            {formatExactVND(biData.avg_price)}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-500">Toàn thị trường Hà Nội</p>
        </div>

        <div className="rounded-2xl border border-teal-100 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-[#475569]">
            <span>Đơn giá trung bình / m²</span>
            <Layers className="h-4 w-4 text-[#0F766E]" />
          </div>
          <p className="mt-2 text-2xl font-bold text-[#0F766E]">
            {formatExactVND(biData.avg_price_per_m2)}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-500">Trên mỗi m² / tháng</p>
        </div>

        <div className="rounded-2xl border border-teal-100 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs text-[#475569]">
            <span>Thời gian lưu tin TB</span>
            <Clock className="h-4 w-4 text-amber-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-amber-700">
            {biData.avg_days_on_market !== null ? `${biData.avg_days_on_market} ngày` : '—'}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-500">Chỉ số độ thanh khoản</p>
        </div>
      </div>

      {/* NHÓM INSIGHT 1: MẶT BẰNG GIÁ THUÊ / M² */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-teal-100 bg-white p-5 shadow-xs">
          <div className="mb-4">
            <span className="inline-block rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#0F766E]">
              Insight 1 · Mặt bằng giá thuê/m²
            </span>
            <h2 className="mt-1 text-base font-bold text-[#134E4A]">
              Đơn giá thuê trung bình (VNĐ/m²) theo Quận/Huyện
            </h2>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={biData.price_by_district.slice(0, 10)}
                margin={{ top: 5, right: 15, left: 0, bottom: 35 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis
                  dataKey="district"
                  tick={{ fontSize: 11 }}
                  angle={-25}
                  textAnchor="end"
                  interval={0}
                />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => [formatExactVND(v), 'Đơn giá/m²']} />
                <Bar
                  dataKey="avg_price_per_m2"
                  name="Đơn giá TB (VNĐ/m²)"
                  fill="#0F766E"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-2xl border border-teal-100 bg-white p-5 shadow-xs">
          <div className="mb-4">
            <span className="inline-block rounded-full bg-sky-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#0369A1]">
              Insight 1 · Theo loại hình
            </span>
            <h2 className="mt-1 text-base font-bold text-[#134E4A]">
              Giá thuê trung bình theo Loại hình nhà ở
            </h2>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={biData.price_by_property_type}
                margin={{ top: 5, right: 15, left: 10, bottom: 25 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="type_name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => [formatExactVND(v), 'Giá thuê TB']} />
                <Bar
                  dataKey="avg_price"
                  name="Giá thuê TB (VNĐ)"
                  fill="#0369A1"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      {/* NHÓM INSIGHT 2: NGUỒN CUNG THEO QUẬN & PHÂN KHÚC */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border border-teal-100 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="mb-4">
            <span className="inline-block rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#0F766E]">
              Insight 2 · Nguồn cung thị trường
            </span>
            <h2 className="mt-1 text-base font-bold text-[#134E4A]">
              Phân bổ số lượng tin đăng theo Quận/Huyện
            </h2>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={biData.price_by_district.slice(0, 10)}
                margin={{ top: 5, right: 15, left: -10, bottom: 35 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis
                  dataKey="district"
                  tick={{ fontSize: 11 }}
                  angle={-25}
                  textAnchor="end"
                  interval={0}
                />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar
                  dataKey="listing_count"
                  name="Số lượng tin đăng"
                  fill="#059669"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-2xl border border-teal-100 bg-white p-5 shadow-xs">
          <div className="mb-4">
            <span className="inline-block rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-700">
              Insight 2 · Phân khúc giá
            </span>
            <h2 className="mt-1 text-base font-bold text-[#134E4A]">
              Cơ cấu phân khúc giá thuê
            </h2>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Pie
                  data={biData.supply_by_segment}
                  dataKey="listing_count"
                  nameKey="label"
                  cx="50%"
                  cy="45%"
                  innerRadius={40}
                  outerRadius={80}
                  paddingAngle={3}
                >
                  {biData.supply_by_segment.map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      {/* NHÓM INSIGHT 3: BIẾN ĐỘNG GIÁ & ĐỘ THANH KHOẢN */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-teal-100 bg-white p-5 shadow-xs">
          <div className="mb-4">
            <span className="inline-block rounded-full bg-sky-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#0369A1]">
              Insight 3 · Biến động theo thời gian
            </span>
            <h2 className="mt-1 text-base font-bold text-[#134E4A]">
              Xu hướng đơn giá/m² qua các tháng
            </h2>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={biData.trend_by_month}
                margin={{ top: 5, right: 15, left: 0, bottom: 15 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => [formatExactVND(v), 'Đơn giá TB/m²']} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line
                  type="monotone"
                  dataKey="avg_price_per_m2"
                  name="Đơn giá TB (VNĐ/m²)"
                  stroke="#0369A1"
                  strokeWidth={2.5}
                  dot={{ r: 4 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-2xl border border-teal-100 bg-white p-5 shadow-xs">
          <div className="mb-4">
            <span className="inline-block rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-700">
              Insight 3 · Độ thanh khoản thị trường
            </span>
            <h2 className="mt-1 text-base font-bold text-[#134E4A]">
              Số ngày lưu tin trung bình (Days on Market) theo Quận
            </h2>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={biData.liquidity_by_district}
                margin={{ top: 5, right: 15, left: -10, bottom: 35 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis
                  dataKey="district"
                  tick={{ fontSize: 11 }}
                  angle={-25}
                  textAnchor="end"
                  interval={0}
                />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => [`${v} ngày`, 'Lưu tin TB']} />
                <Bar
                  dataKey="avg_days_on_market"
                  name="Số ngày lưu tin TB"
                  fill="#D97706"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>
    </div>
  );
}
