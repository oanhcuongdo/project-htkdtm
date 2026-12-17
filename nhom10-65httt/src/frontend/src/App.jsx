import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  Activity, Bell, Building2, CalendarDays, ChevronDown, ChevronLeft, ChevronRight, Heart,
  ChevronsLeft, CircleHelp, Download, FileBarChart2, Filter, LayoutDashboard, LogOut, MapPin,
  Menu, Moon, Pencil, Plus, Search, Settings, Shield, Star, Sun, TableProperties, Target, Trash2,
  TrendingUp, Upload, Users, Sparkles,
} from 'lucide-react';
import {
  Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer,
  PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ReferenceArea,
  ReferenceLine, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis,
} from 'recharts';
import { months } from './data';
import AuthPage from './auth/AuthPage';
import { useAuth } from './auth/AuthContext';
import { useHotelData } from './data/HotelDataProvider';
import { supabase } from './services/supabase';
import PriceImportDialog from './components/PriceImportDialog';
import AiInsightsPanel from './components/AiInsightsPanel';
import SupersetBiPage from './components/SupersetBiPage';
import PerformanceDataPanel from './components/PerformanceDataPanel';
import HotelMapPage from './components/HotelMapPage';
import {
  buildCompetitorBenchmark,
  buildHotelBenchmarkComparison,
  buildSmartInsights,
  calculateHotelKpis,
  calculateRevenueScenario,
  filterPerformanceRecords,
} from './services/kpiInsights';
import {
  buildExecutiveSummary,
  buildParetoAnalysis,
  buildPerformanceForecast,
  buildPriceDistributionStats,
  buildSeasonalityAnalysis,
} from './services/advancedAnalytics';
import { buildPricePositionData, detectPriceAnomalies } from './services/priceAnomalies';
import {
  buildElasticityCurve,
  buildHotelHealthScores,
  buildStressTestScenarios,
} from './services/revenueOptimizer';
import { buildHotelPerformanceMatrix, buildHotelPerformanceRadar } from './services/dashboardCharts';
import { applyTheme, getInitialTheme, toggleTheme } from './services/theme';
import {
  buildDataQualitySummary,
  buildSystemOverview,
  calculatePercentChange,
  getDashboardPeriodRanges,
  isDateInRange,
} from './services/dashboardAnalytics';
import { searchHotels } from './services/hotelSearch';
import { useHotelFavorites } from './data/useHotelFavorites';

const money = (value) => new Intl.NumberFormat('vi-VN').format(value || 0);
const compactMoney = (value) => `${(value / 1000000).toFixed(1)} tr`;
const compactRevenue = (value) => `${(value / 1000000000).toFixed(1)} tỷ`;
const DASHBOARD_YEAR = 2026;
const ESTIMATED_FIELD_LABELS = {
  area: 'khu vực',
  stars: 'hạng sao',
  rating: 'điểm đánh giá',
  room_types: 'loại phòng',
};
const showEstimateLabels = false;
const displaySource = (source) =>
  showEstimateLabels || !source?.startsWith('ƯỚC TÍNH') ? source : '—';
const HOME_NAV = { label: 'Trang tổng quan', path: '/', icon: LayoutDashboard };
const NAV_GROUPS = [
  {
    id: 'analysis',
    label: 'Phân tích kinh doanh',
    icon: Activity,
    paths: ['/prices', '/revenue', '/performance', '/hotels', '/competitors', '/favorites', '/superset', '/map'],
    items: [
      { label: 'Phân tích giá phòng', path: '/prices', icon: TrendingUp },
      { label: 'Phân tích doanh thu', path: '/revenue', icon: FileBarChart2 },
      { label: 'Hiệu quả vận hành khách sạn', path: '/performance', icon: Target },
      { label: 'Danh sách khách sạn', path: '/hotels', icon: Building2 },
      { label: 'Khách sạn yêu thích', path: '/favorites', icon: Heart, userOnly: true },
      { label: 'So sánh khách sạn', path: '/competitors', icon: Activity },
      { label: 'Superset BI (Nhúng)', path: '/superset', icon: LayoutDashboard },
      { label: 'Bản đồ khách sạn', path: '/map', icon: MapPin },
    ],
  },
  {
    id: 'intelligence',
    label: 'Cảnh báo & dự báo',
    icon: Sparkles,
    paths: ['/forecast', '/optimizer', '/anomalies', '/insights'],
    items: [
      { label: 'Dự báo & Tính mùa vụ', path: '/forecast', icon: CalendarDays },
      { label: 'Tối ưu giá & Sức khỏe BI', path: '/optimizer', icon: Sparkles },
      { label: 'Cảnh báo giá bất thường', path: '/anomalies', icon: Activity },
      { label: 'Trợ lý AI & mô phỏng doanh thu', path: '/insights', icon: Target },
    ],
  },
  {
    id: 'management',
    label: 'Quản lý hệ thống',
    icon: Shield,
    adminOnly: true,
    paths: ['/reports', '/data', '/users'],
    items: [
      { label: 'Tạo báo cáo kinh doanh', path: '/reports', icon: TableProperties },
      { label: 'Quản lý dữ liệu giá phòng', path: '/data', icon: TableProperties },
      { label: 'Quản lý tài khoản & quyền', path: '/users', icon: Users },
    ],
  },
];
const isPathInGroup = (group, path) => group.paths.some((item) =>
  item === path || (item === '/hotels' && path.startsWith('/hotels/')));

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [theme, setTheme] = useState(getInitialTheme);
  const [period, setPeriod] = useState('12 tháng qua');
  const [searchTerm, setSearchTerm] = useState('');
  const [searchOpen, setSearchOpen] = useState(false);
  const [toast, setToast] = useState(null);
  const searchInputRef = useRef(null);
  const { user, role, loading: authLoading, error: authError, signOut } = useAuth();
  const { favoriteHotelIds, favoriteError, toggleFavorite } = useHotelFavorites(user?.id);
  const { source, loading, error, refresh, hotels, priceRecords, performanceRecords } = useHotelData();
  const location = useLocation();
  const navigate = useNavigate();
  const searchResults = useMemo(() => {
    return searchHotels(hotels, searchTerm, 6);
  }, [hotels, searchTerm]);
  const [openNavGroups, setOpenNavGroups] = useState(() => ({
    analysis: isPathInGroup(NAV_GROUPS[0], location.pathname),
    intelligence: isPathInGroup(NAV_GROUPS[1], location.pathname),
    management: role === 'admin' && isPathInGroup(NAV_GROUPS[2], location.pathname),
  }));
  const currentTitle = location.pathname === '/profile'
    ? 'Hồ sơ cá nhân'
    : [HOME_NAV, ...NAV_GROUPS.flatMap((group) => group.items)]
      .find((item) => item.path === location.pathname)?.label || 'Chi tiết khách sạn';
  const notify = (message, type = 'success') => { setToast({ message, type }); window.setTimeout(() => setToast(null), 2800); };
  const submitHotelSearch = (event) => {
    event.preventDefault();
    const query = searchTerm.trim();
    if (!query) return;
    setSearchOpen(false);
    if (searchResults.length) {
      navigate(`/hotels/${searchResults[0].id}`);
      return;
    }
    navigate(`/hotels?search=${encodeURIComponent(query)}`);
  };
  const openHotel = (hotel) => {
    setSearchOpen(false);
    navigate(`/hotels/${hotel.id}`);
  };
  const hasEstimates = showEstimateLabels && (
    hotels.some((hotel) => hotel.estimatedFields?.length)
    || priceRecords.some((record) => record.source?.startsWith('ƯỚC TÍNH'))
    || performanceRecords.some((record) => record.source?.startsWith('ƯỚC TÍNH'))
  );

  useEffect(() => {
    const activeGroup = NAV_GROUPS.find((group) => isPathInGroup(group, location.pathname));
    if (activeGroup) {
      setOpenNavGroups((current) => ({ ...current, [activeGroup.id]: true }));
    }
  }, [location.pathname]);

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  const handleToggleTheme = () => {
    setTheme((current) => {
      const next = toggleTheme(current);
      notify(next === 'dark' ? 'Đã bật chế độ tối (Dark Mode)' : 'Đã chuyển sang chế độ sáng');
      return next;
    });
  };

  if (authLoading) return <div className="auth-loading">Đang khởi tạo phiên làm việc...</div>;
  if (location.pathname === '/login') return <AuthPage mode="login" />;
  if (location.pathname === '/register') return <AuthPage mode="register" />;

  return (
    <div className={`app-shell role-${role === 'admin' ? 'admin' : 'user'} ${collapsed ? 'sidebar-collapsed' : ''}`}>
      <aside className={`sidebar ${sidebarOpen ? 'mobile-open' : ''}`}>
        <Link className="brand" to="/" aria-label="Hotel BI trang chủ">
          <span className="brand-mark"><Building2 size={20} /></span>
          <span className="brand-copy"><b>HOTEL<span>BI</span></b><small>INTELLIGENCE SUITE</small></span>
        </Link>
        <div className="workspace-label">MENU CHÍNH</div>
        <nav className="nav-list" aria-label="Điều hướng chính">
          <NavLink to={HOME_NAV.path} end className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`} onClick={() => setSidebarOpen(false)}>
            <HOME_NAV.icon size={18} strokeWidth={1.8} /><span>{HOME_NAV.label}</span><span className="nav-dot" />
          </NavLink>
          {NAV_GROUPS.filter((group) => !group.adminOnly || role === 'admin').map((group) => {
            const GroupIcon = group.icon;
            const expanded = openNavGroups[group.id];
            const active = isPathInGroup(group, location.pathname);
            const visibleItems = group.items.filter((item) => !item.userOnly || role !== 'admin');
            return (
              <div className={`nav-group ${expanded ? 'expanded' : ''} ${active ? 'contains-active' : ''}`} key={group.id}>
                <button
                  type="button"
                  className="nav-group-heading"
                  aria-expanded={Boolean(expanded)}
                  onClick={() => setOpenNavGroups((current) => ({ ...current, [group.id]: !current[group.id] }))}
                >
                  <GroupIcon size={17} strokeWidth={1.8} />
                  <span>{group.label}</span>
                  <small>{visibleItems.length}</small>
                  <ChevronDown size={14} className="nav-group-chevron" />
                </button>
                {expanded && <div className="nav-group-items">
                  {visibleItems.map(({ label, path, icon: ItemIcon }) => (
                    <NavLink key={path} to={path} className={({ isActive }) => `nav-group-link ${isActive ? 'active' : ''}`} onClick={() => setSidebarOpen(false)}>
                      <ItemIcon size={15} strokeWidth={1.8} /><span>{label}</span>
                    </NavLink>
                  ))}
                </div>}
              </div>
            );
          })}
        </nav>
        <div className="sidebar-bottom">
          <NavLink className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`} to="/settings"><Settings size={18} /><span>Cài đặt</span></NavLink>
          <div className="sidebar-help"><div className="help-icon"><CircleHelp size={17} /></div><div><b>Cần trợ giúp?</b><small>Khám phá hướng dẫn sử dụng</small></div><ChevronRight size={16} /></div>
          <button className="collapse-button" onClick={() => setCollapsed(!collapsed)}><ChevronsLeft size={17} /><span>Thu gọn menu</span></button>
        </div>
      </aside>
      {sidebarOpen && <button className="mobile-backdrop" aria-label="Đóng menu" onClick={() => setSidebarOpen(false)} />}
      <main className="main-area">
        <header className="topbar">
          <button className="icon-button mobile-menu" onClick={() => setSidebarOpen(true)} aria-label="Mở menu"><Menu size={19} /></button>
          <div className="breadcrumb"><span>Hotel BI</span><ChevronRight size={14} /><b>{currentTitle}</b></div>
          <div className="topbar-actions">
            <div
              className={`global-search ${searchOpen ? 'search-active' : ''}`}
              onBlur={(event) => {
                if (!event.currentTarget.contains(event.relatedTarget)) setSearchOpen(false);
              }}
            >
              <form className="search-box" role="search" onSubmit={submitHotelSearch} onClick={() => {
                setSearchOpen(true);
                window.requestAnimationFrame(() => searchInputRef.current?.focus());
              }}>
                <Search size={16} />
                <input
                  ref={searchInputRef}
                  value={searchTerm}
                  onChange={(event) => { setSearchTerm(event.target.value); setSearchOpen(true); }}
                  onFocus={() => setSearchOpen(true)}
                  onKeyDown={(event) => { if (event.key === 'Escape') setSearchOpen(false); }}
                  placeholder="Tìm khách sạn..."
                  aria-label="Tìm khách sạn"
                  aria-autocomplete="list"
                  aria-controls="hotel-search-results"
                  aria-expanded={searchOpen && Boolean(searchTerm.trim())}
                />
              </form>
              {searchOpen && searchTerm.trim() && <div className="search-results" id="hotel-search-results" role="listbox">
                {searchResults.length
                  ? searchResults.map((hotel) => <button type="button" role="option" key={hotel.id} onClick={() => openHotel(hotel)}>
                    <span><b>{hotel.name}</b><small>{hotel.area ? `${hotel.area}, ` : ''}{hotel.city}</small></span>
                    <ChevronRight size={14} />
                  </button>)
                  : <div className="search-empty">Không tìm thấy khách sạn. Nhấn Enter để mở danh sách đã lọc.</div>}
              </div>}
            </div>
            {location.pathname === '/' && <label className="period-select"><CalendarDays size={15} /><select value={period} onChange={(event) => setPeriod(event.target.value)} aria-label="Khoảng thời gian"><option>12 tháng qua</option><option>6 tháng qua</option><option>3 tháng qua</option><option>{`Năm ${DASHBOARD_YEAR}`}</option></select><ChevronDown size={14} /></label>}
            <button
              type="button"
              className="icon-button theme-toggle"
              aria-label={theme === 'dark' ? 'Chuyển sang chế độ sáng' : 'Chuyển sang chế độ tối'}
              title={theme === 'dark' ? 'Chế độ sáng' : 'Chế độ tối (Dark Mode)'}
              onClick={handleToggleTheme}
            >
              {theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
            </button>
            <button className="icon-button notification-button" aria-label="Thông báo" onClick={() => notify('Bạn đang xem dữ liệu mới nhất')}><Bell size={18} /><i /></button>
            {user ? (
              <div className="user-profile">
                <Link to="/profile" className="profile-link" aria-label="Mở hồ sơ cá nhân">
                  <div className="avatar">{(user.email || 'U').slice(0, 1).toUpperCase()}</div>
                  <div className="user-copy"><b>{user.email}</b><small className={`role-indicator ${role}`}>{role === 'admin' ? 'Quản trị viên' : 'Người dùng'}</small></div>
                </Link>
                <button className="icon-button auth-logout" aria-label="Đăng xuất" onClick={() => signOut().then(() => notify('Đã đăng xuất')).catch((signOutError) => notify(signOutError.message, 'error'))}><LogOut size={15} /></button>
              </div>
            ) : (
              <div className="auth-header-actions">
                <Link className="button button-outline" to="/login">Đăng nhập</Link>
                <Link className="button button-primary" to="/register">Đăng ký</Link>
              </div>
            )}
          </div>
        </header>
        <div className="page-wrap">
          {favoriteError && <div className="auth-error app-auth-error" role="alert">{favoriteError}</div>}
          {hasEstimates && <div className="estimate-notice">Dữ liệu được gắn nhãn ƯỚC TÍNH chỉ mang tính tham khảo, chưa được xác minh và không phải giá niêm yết.</div>}
          {authError && <div className="auth-error app-auth-error" role="alert">{authError}</div>}
          {loading ? <div className="panel data-state"><span className="loading-spinner" />Đang tải dữ liệu...</div>
            : error ? <div className="panel data-state error-state"><b>Không thể tải dữ liệu</b><span>{error}</span><button className="button button-outline" onClick={refresh}>Thử lại</button></div>
              : <Routes>
                <Route path="/" element={<Dashboard period={period} role={role} />} />
                <Route path="/prices" element={<PriceAnalysis />} />
                <Route path="/forecast" element={<ForecastAndSeasonality />} />
                <Route path="/optimizer" element={<RevenueOptimizerPage />} />
                <Route path="/anomalies" element={<PriceAnomalyAnalysis />} />
                <Route path="/revenue" element={<RevenueAnalysis />} />
                <Route path="/performance" element={<Performance />} />
                <Route path="/hotels" element={<HotelAnalysis notify={notify} favoriteHotelIds={favoriteHotelIds} onToggleFavorite={toggleFavorite} />} />
                <Route path="/favorites" element={role === 'admin' ? <AccessDenied /> : <HotelAnalysis notify={notify} favoritesOnly favoriteHotelIds={favoriteHotelIds} onToggleFavorite={toggleFavorite} />} />
                <Route path="/hotels/:hotelId" element={<HotelDetail />} />
                <Route path="/competitors" element={<CompetitorAnalysis notify={notify} />} />
                <Route path="/superset" element={<SupersetBiPage />} />
                <Route path="/map" element={<HotelMapPage />} />
                <Route path="/insights" element={<InsightWorkbench role={role} />} />
                <Route path="/reports" element={role === 'admin' ? <Reports notify={notify} /> : <AccessDenied />} />
                <Route path="/data" element={role === 'admin' ? <DataManagement notify={notify} /> : <AccessDenied />} />
                <Route path="/users" element={role === 'admin' ? <UserManagement notify={notify} /> : <AccessDenied />} />
                <Route path="/settings" element={<SettingsPage notify={notify} theme={theme} onToggleTheme={handleToggleTheme} />} />
                <Route path="/profile" element={user ? <ProfilePage notify={notify} /> : <Navigate to="/login" replace />} />
                <Route path="*" element={<Dashboard period={period} role={role} />} />
              </Routes>}
          <footer className="footer"><span>Hotel Business Intelligence <b>·</b> Hệ thống hỗ trợ quyết định kinh doanh</span><span>© {DASHBOARD_YEAR} Hotel BI</span></footer>
        </div>
      </main>
      {toast && <div className={`toast ${toast.type === 'error' ? 'toast-error' : ''}`}><span className="toast-check">{toast.type === 'error' ? '!' : '✓'}</span>{toast.message}</div>}
    </div>
  );
}

function PageHeading({ eyebrow, title, description, action }) {
  return <div className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{action}</div>;
}
function SelectFilter({ label, value, options, onChange }) {
  return <label className="filter-field"><span>{label}</span><div className="filter-select"><select value={value} onChange={(event) => onChange(event.target.value)}><option value="Tất cả">Tất cả</option>{options.map((option) => <option key={option} value={option}>{option}</option>)}</select><ChevronDown size={14} /></div></label>;
}
function Panel({ title, subtitle, action, className = '', children }) {
  return <section className={`panel ${className}`}><div className="panel-heading"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>{children}</section>;
}
function ChartTooltip({ active, payload, label, currency = true }) {
  if (!active || !payload?.length) return null;
  return <div className="chart-tooltip"><b>{label}</b>{payload.map((item) => <div key={item.dataKey}><i style={{ background: item.color }} />{item.name}: <strong>{currency ? money(item.value) : `${item.value}${item.unit || ''}`}</strong></div>)}</div>;
}
function PortfolioMatrixTooltip({ active, payload }) {
  const hotel = payload?.[0]?.payload;
  if (!active || !hotel) return null;
  return (
    <div className="position-tooltip">
      <b>{hotel.hotel}</b>
      <span>{hotel.city || 'Chưa rõ khu vực'}</span>
      <span>Công suất: <strong>{hotel.occupancy.toFixed(1)}%</strong></span>
      <span>RevPAR: <strong>{money(Math.round(hotel.revpar))} ₫</strong></span>
      <span>ADR: <strong>{money(Math.round(hotel.adr))} ₫</strong></span>
      <span>Doanh thu kỳ: <strong>{money(Math.round(hotel.revenue))} ₫</strong></span>
    </div>
  );
}
function ChartLegend({ entries }) { return <div className="chart-legend">{entries.map(([color, label]) => <span key={label}><i style={{ background: color }} />{label}</span>)}</div>; }

function EmptyData({ children = 'Chưa có dữ liệu nguồn để hiển thị.' }) {
  return <div className="empty-state">{children}</div>;
}

function PricePositionTooltip({ active, payload }) {
  const item = payload?.[0]?.payload;
  if (!active || !item) return null;
  return (
    <div className="position-tooltip">
      <b>{item.hotel}</b>
      <span>{item.city} · {item.roomType}{item.stars ? ` · ${item.stars} sao` : ''}</span>
      <span>Giá: <strong>{money(item.price)} ₫</strong></span>
      <span>Trung vị đối chứng: <strong>{money(item.benchmark)} ₫</strong></span>
      <span>Lệch giá: <strong>{item.deviationPercent > 0 ? '+' : ''}{item.deviationPercent}%</strong></span>
      <span>Công suất: <strong>{item.occupancy.toFixed(1)}%</strong></span>
      <span>Số đối chứng: <strong>{item.peerCount} khách sạn</strong></span>
    </div>
  );
}

function averagePrice(records) {
  return records.length
    ? Math.round(records.reduce((sum, record) => sum + record.price, 0) / records.length)
    : null;
}

function summarizePerformance(records) {
  const total = { revenue: 0, roomsSold: 0, roomsAvailable: 0 };
  const monthly = new Map();
  const hotels = new Map();

  records.forEach((record) => {
    const month = String(record.month).slice(0, 7);
    const monthSummary = monthly.get(month) || { month, revenue: 0, roomsSold: 0, roomsAvailable: 0 };
    const hotelSummary = hotels.get(record.hotelId) || {
      hotelId: record.hotelId,
      hotel: record.hotel,
      city: record.city,
      revenue: 0,
      roomsSold: 0,
      roomsAvailable: 0,
    };

    [total, monthSummary, hotelSummary].forEach((summary) => {
      summary.revenue += record.roomRevenue;
      summary.roomsSold += record.roomsSold;
      summary.roomsAvailable += record.roomsAvailable;
    });

    monthly.set(month, monthSummary);
    hotels.set(record.hotelId, hotelSummary);
  });

  const withRates = (summary) => ({
    ...summary,
    adr: summary.roomsSold ? summary.revenue / summary.roomsSold : 0,
    occupancy: summary.roomsAvailable ? summary.roomsSold / summary.roomsAvailable * 100 : 0,
    revpar: summary.roomsAvailable ? summary.revenue / summary.roomsAvailable : 0,
  });

  return {
    total: withRates(total),
    monthly: [...monthly.values()].sort((first, second) => first.month.localeCompare(second.month)).map(withRates),
    hotels: [...hotels.values()].map(withRates),
  };
}

function Dashboard({ period, role }) {
  const { hotels, priceRecords, performanceRecords } = useHotelData();
  const navigate = useNavigate();
  const monthsToShow = period === '3 tháng qua' ? 3 : period === '6 tháng qua' ? 6 : 12;
  const { current: currentRange, previous: previousRange } = getDashboardPeriodRanges(
    period,
    new Date(),
    DASHBOARD_YEAR,
  );
  const pricesForPeriod = priceRecords.filter((record) => {
    return isDateInRange(record.capturedAt || record.date, currentRange);
  });
  const previousPricesForPeriod = priceRecords.filter((record) => {
    return isDateInRange(record.capturedAt || record.date, previousRange);
  });
  const performanceForPeriod = performanceRecords.filter((record) => {
    return isDateInRange(record.month, currentRange);
  });
  const previousPerformanceForPeriod = performanceRecords.filter((record) => {
    return isDateInRange(record.month, previousRange);
  });
  const performanceSummary = summarizePerformance(performanceForPeriod);
  const previousPerformanceSummary = summarizePerformance(previousPerformanceForPeriod);
  const performanceChartData = performanceSummary.monthly.slice(-monthsToShow);
  const performancePeriodLabel = period;
  const pricesByMonth = new Map();
  pricesForPeriod.forEach((record) => {
    const month = record.date?.slice(0, 7);
    if (!month) return;
    const records = pricesByMonth.get(month) || [];
    records.push(record);
    pricesByMonth.set(month, records);
  });
  const chartData = [...pricesByMonth.entries()]
    .sort(([first], [second]) => first.localeCompare(second))
    .slice(-monthsToShow)
    .map(([month, records]) => ({
      month,
      avgPrice: averagePrice(records),
    }));
  const avgPrice = averagePrice(pricesForPeriod);
  const knownStars = hotels.filter((hotel) => hotel.stars > 0);
  const segmentData = [5, 4, 3, 2, 1].map((stars, index) => ({
    name: `${stars} sao`,
    value: knownStars.length
      ? Math.round(knownStars.filter((hotel) => hotel.stars === stars).length / knownStars.length * 100)
      : 0,
    color: ['#3569e8', '#6ca6f5', '#b7d3fa', '#dce7fa', '#e9eef7'][index],
  })).filter((segment) => segment.value > 0);
  const pricesByHotel = new Map();
  priceRecords.forEach((record) => {
    const records = pricesByHotel.get(record.hotelId) || [];
    records.push(record);
    pricesByHotel.set(record.hotelId, records);
  });
  const topHotels = hotels
    .map((hotel) => ({ hotel: hotel.name, price: averagePrice(pricesByHotel.get(hotel.id) || []) }))
    .filter((hotel) => hotel.price !== null)
    .sort((first, second) => second.price - first.price)
    .slice(0, 10)
    .map((hotel) => ({ ...hotel, price: hotel.price / 1000000 }));
  const performanceMatrix = buildHotelPerformanceMatrix(performanceSummary.hotels);
  const performanceRadar = buildHotelPerformanceRadar(performanceSummary.hotels);
  const systemOverview = buildSystemOverview(hotels, priceRecords, performanceRecords);
  const anomalies = useMemo(() => detectPriceAnomalies(priceRecords), [priceRecords]);
  const executiveSummary = useMemo(
    () => buildExecutiveSummary({ hotels, priceRecords, performanceRecords: performanceForPeriod, anomalies }),
    [hotels, priceRecords, performanceForPeriod, anomalies],
  );
  const priceChange = pricesForPeriod.length && previousPricesForPeriod.length
    ? calculatePercentChange(avgPrice, averagePrice(previousPricesForPeriod))
    : null;
  const performanceChange = (metric) => performanceForPeriod.length && previousPerformanceForPeriod.length
    ? calculatePercentChange(performanceSummary.total[metric], previousPerformanceSummary.total[metric])
    : null;
  const radarColors = ['#3268e9', '#26a780', '#df9a43'];
  const kpis = [
    { label: 'Giá phòng trung bình', value: avgPrice === null ? '—' : compactMoney(avgPrice), unit: avgPrice === null ? 'Chưa có snapshot' : 'triệu VNĐ / snapshot', change: priceChange, note: 'Chưa đủ dữ liệu kỳ trước', icon: TrendingUp, color: 'cyan' },
    { label: 'Doanh thu phòng', value: performanceForPeriod.length ? compactRevenue(performanceSummary.total.revenue) : '—', unit: performanceForPeriod.length ? performancePeriodLabel : 'Chưa có dữ liệu vận hành', change: performanceChange('revenue'), note: 'Chưa đủ dữ liệu kỳ trước', icon: FileBarChart2, color: 'green' },
    { label: 'Công suất phòng', value: performanceForPeriod.length ? `${performanceSummary.total.occupancy.toFixed(1)}%` : '—', unit: 'Đêm phòng đã bán / khả dụng', change: performanceChange('occupancy'), note: 'Chưa đủ dữ liệu kỳ trước', icon: Users, color: 'orange' },
    { label: 'RevPAR', value: performanceForPeriod.length ? compactMoney(performanceSummary.total.revpar) : '—', unit: performanceForPeriod.length ? 'triệu VNĐ / đêm khả dụng' : 'Chưa có dữ liệu vận hành', change: performanceChange('revpar'), note: 'Chưa đủ dữ liệu kỳ trước', icon: Target, color: 'pink' },
  ];
  const isAdmin = role === 'admin';
  return <>
    <PageHeading
      eyebrow={isAdmin ? 'BẢNG ĐIỀU HÀNH QUẢN TRỊ' : 'TỔNG QUAN PHÂN TÍCH'}
      title={isAdmin ? 'Tình hình vận hành & dữ liệu' : 'Cái nhìn thị trường khách sạn'}
      description={isAdmin
        ? 'Theo dõi hiệu suất danh mục, độ đầy đủ dữ liệu và các chỉ số cần xử lý.'
        : 'Khám phá giá phòng, doanh thu và hiệu suất khách sạn theo dữ liệu hiện có.'}
      action={isAdmin
        ? <Link className="button button-primary" to="/data"><TableProperties size={15} />Kiểm tra dữ liệu</Link>
        : <Link className="button button-outline" to="/competitors"><Activity size={15} />So sánh khách sạn</Link>}
    />
    <div className="dashboard-context">
      <span><Building2 size={14} />{hotels.length} khách sạn</span>
      <span><TableProperties size={14} />{priceRecords.length} snapshot giá</span>
    </div>
    <div className="kpi-grid">{kpis.map(({ label, value, unit, change, note, icon: Icon, color }) => <div className="kpi-card" key={label}><div className="kpi-top"><span>{label}</span><span className={`kpi-icon ${color}`}><Icon size={17} /></span></div><div className="kpi-value">{value}</div><div className="kpi-bottom"><span>{unit}</span><span className={`kpi-comparison ${change === null || change === undefined ? 'neutral' : change > 0 ? 'increase' : change < 0 ? 'decrease' : 'neutral'}`}>{change === null || change === undefined ? note : `${change > 0 ? '+' : ''}${change.toFixed(1)}% kỳ trước`}</span></div></div>)}</div>
    {executiveSummary.length > 0 && (
      <Panel title="Tóm tắt điều hành tự động" subtitle="Nhận định trọng yếu tổng hợp từ dữ liệu thực tế" className="executive-panel">
        <div className="executive-grid">
          {executiveSummary.map((item) => (
            <Link key={item.id} to={item.to} className={`executive-card tone-${item.tone}`}>
              <span>{item.label}</span>
              <p>{item.text}</p>
            </Link>
          ))}
        </div>
      </Panel>
    )}
    {isAdmin && <Panel
      title="Tổng quan hệ thống"
      subtitle="Quy mô dữ liệu hiện có trong danh mục"
      className="system-overview-panel"
      action={<Link className="button button-outline" to="/data">Kiểm tra dữ liệu</Link>}
    >
      <div className="system-overview-grid">
        <div><span>Khách sạn</span><b>{systemOverview.hotelCount}</b><small>Trong danh mục</small></div>
        <div><span>Snapshot giá</span><b>{systemOverview.priceSnapshotCount}</b><small>Giá phòng đã ghi nhận</small></div>
        <div><span>Bản ghi vận hành</span><b>{systemOverview.performanceRecordCount}</b><small>Dữ liệu theo tháng</small></div>
        <div><span>Cập nhật giá gần nhất</span><b className="overview-date">{systemOverview.latestSnapshotAt ? new Date(systemOverview.latestSnapshotAt).toLocaleDateString('vi-VN') : '—'}</b><small>{systemOverview.latestSnapshotAt ? new Date(systemOverview.latestSnapshotAt).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }) : 'Chưa có snapshot'}</small></div>
      </div>
    </Panel>}
    <details className="dashboard-details" open>
      <summary><span><b>Phân tích chi tiết</b><small>7 biểu đồ về xu hướng giá, doanh thu và hiệu suất</small></span><ChevronDown size={16} /></summary>
      <div className="dashboard-grid">
      <Panel title="Xu hướng giá phòng ghi nhận" subtitle="Giá trung bình theo tháng ghi nhận · VNĐ"><ChartLegend entries={[['#3268e9', 'Giá snapshot']]} />{chartData.length ? <div className="chart-area"><ResponsiveContainer width="100%" height="100%"><LineChart data={chartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 11 }} /><YAxis axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 11 }} tickFormatter={(value) => `${(value / 1000000).toFixed(0)}tr`} width={38} /><Tooltip content={<ChartTooltip />} /><Line type="monotone" dataKey="avgPrice" name="Giá snapshot" stroke="#3268e9" strokeWidth={2.5} dot={{ r: 3, fill: '#fff', strokeWidth: 2 }} activeDot={{ r: 5 }} /></LineChart></ResponsiveContainer></div> : <EmptyData />}</Panel>
      <Panel title="Phân khúc khách sạn" subtitle="Chỉ các khách sạn có hạng sao được ghi nhận">{segmentData.length ? <><div className="segment-chart"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={segmentData} dataKey="value" nameKey="name" innerRadius={57} outerRadius={80} paddingAngle={4} stroke="none">{segmentData.map((item) => <Cell key={item.name} fill={item.color} />)}</Pie><Tooltip formatter={(value) => `${value}%`} /></PieChart></ResponsiveContainer><div className="donut-label"><b>{knownStars.length}</b><span>có hạng sao</span></div></div><div className="segment-legend">{segmentData.map((item) => <div key={item.name}><span><i style={{ background: item.color }} />{item.name}</span><b>{item.value}%</b></div>)}</div></> : <EmptyData />}</Panel>
      <Panel title="Doanh thu phòng" subtitle="Tổng hợp theo tháng · VNĐ">{performanceChartData.length ? <div className="chart-area"><ResponsiveContainer width="100%" height="100%"><BarChart data={performanceChartData}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={compactRevenue} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={44} /><Tooltip content={<ChartTooltip />} /><Bar dataKey="revenue" name="Doanh thu phòng" fill="#27a77a" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div> : <EmptyData>Chưa có dữ liệu doanh thu được cung cấp.</EmptyData>}</Panel>
      <Panel title="Top khách sạn theo giá ghi nhận" subtitle="Trung bình giá snapshot · triệu VNĐ">{topHotels.length ? <div className="top-hotel-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={topHotels} layout="vertical" margin={{ left: 5, right: 12, top: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" horizontal={false} /><XAxis type="number" axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 10 }} tickFormatter={(value) => `${value}tr`} /><YAxis type="category" dataKey="hotel" axisLine={false} tickLine={false} tick={{ fill: '#626d80', fontSize: 10 }} width={96} /><Tooltip formatter={(value) => [`${value} triệu VNĐ`, 'Giá snapshot']} /><Bar dataKey="price" fill="#4d7cf3" radius={[0, 4, 4, 0]} barSize={12} /></BarChart></ResponsiveContainer></div> : <EmptyData />}</Panel>
      <Panel title="Ma trận hiệu suất khách sạn" subtitle="Công suất so với RevPAR · đường chia thể hiện trung vị danh mục">
        {performanceMatrix.hotels.length ? <>
          <div className="matrix-legend">
            <span><i className="matrix-leader" />Dẫn đầu</span>
            <span><i className="matrix-rate" />Tối ưu giá</span>
            <span><i className="matrix-demand" />Cân bằng công suất</span>
            <span><i className="matrix-improve" />Cần cải thiện</span>
          </div>
          <div className="chart-area dashboard-matrix-chart">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
                <ReferenceArea x1={performanceMatrix.medianOccupancy} x2={100} y1={performanceMatrix.medianRevpar} y2={performanceMatrix.maxRevpar * 1.12} fill="#eaf7f2" fillOpacity={0.75} />
                <ReferenceArea x1={0} x2={performanceMatrix.medianOccupancy} y1={performanceMatrix.medianRevpar} y2={performanceMatrix.maxRevpar * 1.12} fill="#fff5e8" fillOpacity={0.7} />
                <ReferenceArea x1={performanceMatrix.medianOccupancy} x2={100} y1={0} y2={performanceMatrix.medianRevpar} fill="#edf3ff" fillOpacity={0.65} />
                <CartesianGrid stroke="#e9eef5" strokeDasharray="3 5" />
                <XAxis type="number" dataKey="occupancy" name="Công suất" domain={[0, 100]} tickFormatter={(value) => `${value}%`} tick={{ fill: '#8b98aa', fontSize: 9 }} axisLine={false} tickLine={false} />
                <YAxis type="number" dataKey="revpar" name="RevPAR" domain={[0, performanceMatrix.maxRevpar * 1.12]} tickFormatter={(value) => `${(value / 1000000).toFixed(0)}tr`} tick={{ fill: '#8b98aa', fontSize: 9 }} axisLine={false} tickLine={false} width={38} />
                <ZAxis type="number" dataKey="revenue" range={[55, 280]} />
                <ReferenceLine x={performanceMatrix.medianOccupancy} stroke="#688078" strokeDasharray="4 4" />
                <ReferenceLine y={performanceMatrix.medianRevpar} stroke="#688078" strokeDasharray="4 4" />
                <Tooltip cursor={{ strokeDasharray: '3 3' }} content={<PortfolioMatrixTooltip />} />
                <Scatter
                  data={performanceMatrix.hotels}
                  fill="#3268e9"
                  fillOpacity={0.82}
                  stroke="#fff"
                  strokeWidth={1.5}
                  style={{ cursor: 'pointer' }}
                  onClick={(point) => {
                    const hotelId = point?.hotelId ?? point?.payload?.hotelId;
                    if (hotelId) navigate(`/hotels/${hotelId}`);
                  }}
                >
                  {performanceMatrix.hotels.map((hotel) => (
                    <Cell
                      key={hotel.hotelId}
                      fill={hotel.quadrant === 'leader' ? '#27a77a' : hotel.quadrant === 'optimize-rate' ? '#df9a43' : hotel.quadrant === 'balance-demand' ? '#4d7cf3' : '#9ba6b5'}
                    />
                  ))}
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </> : <EmptyData>Chưa có dữ liệu vận hành theo khách sạn để dựng ma trận.</EmptyData>}
      </Panel>
      <Panel title="Chân dung hiệu suất top khách sạn" subtitle="Radar chuẩn hóa theo chỉ số cao nhất trong danh mục kỳ này">
        {performanceRadar.hotels.length ? <>
          <div className="chart-area dashboard-radar-chart">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={performanceRadar.data} outerRadius="68%">
                <PolarGrid stroke="#e8edf4" />
                <PolarAngleAxis dataKey="metric" tick={{ fill: '#78869a', fontSize: 9 }} />
                <PolarRadiusAxis angle={30} domain={[0, 100]} tick={false} axisLine={false} />
                {performanceRadar.hotels.map((hotel, index) => (
                  <Radar
                    key={hotel.hotelId}
                    name={hotel.hotel}
                    dataKey={String(hotel.hotelId)}
                    stroke={radarColors[index % radarColors.length]}
                    fill={radarColors[index % radarColors.length]}
                    fillOpacity={0.13}
                    strokeWidth={2}
                  />
                ))}
                <Tooltip formatter={(value) => [`${value}/100`, 'Chỉ số tương đối']} />
                <Legend wrapperStyle={{ fontSize: '9px' }} />
              </RadarChart>
            </ResponsiveContainer>
          </div>
          <div className="radar-note">100 = giá trị cao nhất trong danh mục của kỳ đang chọn. So sánh hình dạng các chỉ số, không phải giá trị tuyệt đối.</div>
        </> : <EmptyData>Chưa có dữ liệu vận hành để so sánh các khách sạn.</EmptyData>}
      </Panel>
      <Panel title="Công suất phòng" subtitle="Đêm phòng đã bán / khả dụng" className="panel-full">{performanceChartData.length ? <div className="chart-area"><ResponsiveContainer width="100%" height="100%"><LineChart data={performanceChartData}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis domain={[0, 100]} tickFormatter={(value) => `${value}%`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={38} /><Tooltip formatter={(value) => [`${Number(value).toFixed(1)}%`, 'Công suất']} /><Line dataKey="occupancy" name="Công suất phòng" stroke="#7298f5" strokeWidth={2.5} dot={false} /></LineChart></ResponsiveContainer></div> : <EmptyData>Chưa có dữ liệu công suất phòng.</EmptyData>}</Panel>
      </div>
    </details>
  </>;
}

function PriceAnalysis() {
  const { priceRecords, cities, roomTypes } = useHotelData();
  const [city, setCity] = useState('Tất cả');
  const [stars, setStars] = useState('Tất cả');
  const [room, setRoom] = useState('Tất cả');
  const [month, setMonth] = useState('Tất cả');
  const [minPrice, setMinPrice] = useState('');
  const [maxPrice, setMaxPrice] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [statsGroupBy, setStatsGroupBy] = useState('stars');
  const filtered = useMemo(() => priceRecords.filter((row) =>
    (city === 'Tất cả' || row.city === city) &&
    (stars === 'Tất cả' || `${row.stars} sao` === stars) &&
    (room === 'Tất cả' || row.roomType === room) &&
    (month === 'Tất cả' || row.month === month) &&
    (minPrice === '' || row.price >= Number(minPrice)) &&
    (maxPrice === '' || row.price <= Number(maxPrice)) &&
    row.hotel.toLowerCase().includes(search.toLowerCase())), [priceRecords, city, stars, room, month, minPrice, maxPrice, search]);
  const priceStats = useMemo(
    () => buildPriceDistributionStats(filtered, statsGroupBy),
    [filtered, statsGroupBy],
  );
  const byMonth = [...new Set(filtered.map((row) => row.date.slice(0, 7)))].sort().map((month) => ({
    month,
    price: averagePrice(filtered.filter((row) => row.date.startsWith(month))),
  }));
  const byCity = cities.map((name) => ({
    city: name.replace('TP. Hồ Chí Minh', 'TP.HCM'),
    price: averagePrice(filtered.filter((row) => row.city === name)),
  })).filter((row) => row.price !== null);
  const rows = filtered.slice((page - 1) * 10, page * 10);
  return <>
    <PageHeading eyebrow="PHÂN TÍCH GIÁ PHÒNG" title="Biến động giá phòng" description={showEstimateLabels ? 'Bản ghi có nguồn và giá ước tính đều được gắn nhãn; giá ước tính không phải giá niêm yết.' : 'Theo dõi biến động giá phòng theo thời gian.'} action={<button className="button button-outline" disabled={!filtered.length} onClick={() => exportCsv(filtered, 'hotel-bi-gia-phong.csv')}><Download size={15} />Xuất dữ liệu</button>} />
    <div className="filter-bar"><div className="filter-title"><Filter size={15} />Bộ lọc</div><SelectFilter label="Khu vực" value={city} options={cities} onChange={(value) => { setCity(value); setPage(1); }} /><SelectFilter label="Hạng sao" value={stars} options={['2 sao', '3 sao', '4 sao', '5 sao']} onChange={(value) => { setStars(value); setPage(1); }} /><SelectFilter label="Loại phòng" value={room} options={roomTypes} onChange={(value) => { setRoom(value); setPage(1); }} /><SelectFilter label="Tháng" value={month} options={months} onChange={(value) => { setMonth(value); setPage(1); }} /><label className="filter-field"><span>Giá từ (₫)</span><input className="filter-input" type="number" min="0" value={minPrice} onChange={(event) => { setMinPrice(event.target.value); setPage(1); }} placeholder="Tối thiểu" /></label><label className="filter-field"><span>Giá đến (₫)</span><input className="filter-input" type="number" min="0" value={maxPrice} onChange={(event) => { setMaxPrice(event.target.value); setPage(1); }} placeholder="Tối đa" /></label><div className="filter-count">{filtered.length} bản ghi</div></div>
    <div className="price-chart-grid">
      <Panel title="Giá phòng trung bình theo tháng" subtitle="VNĐ / snapshot">{byMonth.length ? <div className="chart-area medium-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={byMonth} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={(v) => `${(v / 1000000).toFixed(0)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={34} /><Tooltip content={<ChartTooltip />} /><Line dataKey="price" name="Giá snapshot" stroke="#3268e9" strokeWidth={2.5} dot={false} /></LineChart></ResponsiveContainer></div> : <EmptyData />}</Panel>
      <Panel title="Giá phòng theo khu vực" subtitle="VNĐ / snapshot">{byCity.length ? <div className="chart-area medium-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={byCity} margin={{ top: 10, right: 5, left: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="city" tick={{ fontSize: 9, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={(v) => `${(v / 1000000).toFixed(0)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={34} /><Tooltip content={<ChartTooltip />} /><Bar dataKey="price" name="Giá snapshot" fill="#7298f5" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div> : <EmptyData />}</Panel>
    </div>
    <Panel
      title="Thống kê phân phối giá theo phân khúc"
      subtitle="Phân tích mô tả: Min, Tứ phân vị (Q1–Trung vị–Q3), Max, Độ lệch chuẩn và Hệ số biến thiên (CV%)"
      action={
        <div className="segmented-toggle">
          <button type="button" className={statsGroupBy === 'stars' ? 'active' : ''} onClick={() => setStatsGroupBy('stars')}>Theo hạng sao</button>
          <button type="button" className={statsGroupBy === 'city' ? 'active' : ''} onClick={() => setStatsGroupBy('city')}>Theo khu vực</button>
        </div>
      }
    >
      {priceStats.length ? (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>PHÂN KHÚC</th><th>SỐ MẪU</th><th>THẤP NHẤT</th><th>Q1 (25%)</th><th>TRUNG VỊ</th><th>Q3 (75%)</th><th>CAO NHẤT</th><th>ĐỘ LỆCH CHUẨN</th><th>CV (%)</th></tr>
            </thead>
            <tbody>
              {priceStats.map((item) => (
                <tr key={item.label}>
                  <td><b>{item.label}</b></td>
                  <td>{item.count}</td>
                  <td>{money(item.min)} ₫</td>
                  <td>{money(item.q1)} ₫</td>
                  <td className="money-cell">{money(item.median)} ₫</td>
                  <td>{money(item.q3)} ₫</td>
                  <td>{money(item.max)} ₫</td>
                  <td>{money(item.stdDev)} ₫</td>
                  <td><span className={`cv-badge ${item.cvPercent >= 35 ? 'high' : item.cvPercent >= 20 ? 'mid' : 'low'}`}>{item.cvPercent}%</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <EmptyData>Không đủ dữ liệu giá để tính thống kê phân phối.</EmptyData>}
    </Panel>
    <Panel title="Dữ liệu giá phòng chi tiết" subtitle="Danh sách bản ghi giá phòng đã thu thập" action={<label className="table-search"><Search size={14} /><input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Tìm khách sạn..." /></label>}>
      <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>ĐỊA ĐIỂM</th><th>HẠNG</th><th>LOẠI PHÒNG</th><th>GIÁ SNAPSHOT</th><th>NGÀY LƯU TRÚ</th><th>NGÀY GHI NHẬN</th><th>NGUỒN</th></tr></thead><tbody>{rows.map((row) => <tr key={row.id}><td><b>{row.hotel}</b></td><td>{row.city}</td><td>{row.stars ? <span className="stars">{'★'.repeat(row.stars)}</span> : '—'}</td><td>{row.roomType}</td><td className="money-cell">{money(row.price)} ₫</td><td>{row.stayDate || '—'}</td><td>{row.date}</td><td><span className="source-tag">{displaySource(row.source)}</span></td></tr>)}</tbody></table>{rows.length === 0 && <div className="empty-state">Không tìm thấy dữ liệu phù hợp với bộ lọc.</div>}</div><Pagination page={page} total={filtered.length} onChange={setPage} />
    </Panel>
  </>;
}

function ForecastAndSeasonality() {
  const { hotels, cities, performanceRecords } = useHotelData();
  const [city, setCity] = useState('Tất cả');
  const [stars, setStars] = useState('Tất cả');
  const [horizon, setHorizon] = useState('3 tháng');

  const scopedRecords = useMemo(
    () => filterPerformanceRecords(performanceRecords, hotels, { city, stars, period: 'Tất cả', reportYear: DASHBOARD_YEAR }),
    [performanceRecords, hotels, city, stars],
  );
  const { monthly } = useMemo(() => summarizePerformance(scopedRecords), [scopedRecords]);
  const horizonCount = horizon === '6 tháng' ? 6 : 3;
  const forecast = useMemo(() => buildPerformanceForecast(monthly, horizonCount), [monthly, horizonCount]);
  const seasonality = useMemo(() => buildSeasonalityAnalysis(scopedRecords), [scopedRecords]);

  const exportForecastCsv = () => {
    const rows = forecast.series.map((item) => ({
      month: item.month,
      type: item.isForecast ? 'Dự báo' : 'Thực tế',
      revenue: item.isForecast ? item.forecastRevenue : item.actualRevenue,
      occupancy: item.isForecast ? item.forecastOccupancy : item.actualOccupancy,
      revpar: item.isForecast ? item.forecastRevpar : item.actualRevpar,
    }));
    exportCsv(rows, 'hotel-bi-du-bao-mua-vu.csv');
  };

  return <>
    <PageHeading
      eyebrow="PHÂN TÍCH DỰ BÁO & MÙA VỤ (PREDICTIVE BI)"
      title="Dự báo doanh thu & Tính mùa vụ"
      description="Dự báo chuỗi thời gian bằng hồi quy tuyến tính OLS và phân tích chỉ số mùa vụ (Seasonality Index) theo khu vực – tháng."
      action={<button className="button button-outline" disabled={!forecast.ready} onClick={exportForecastCsv}><Download size={15} />Xuất dự báo CSV</button>}
    />
    <div className="filter-bar">
      <div className="filter-title"><Filter size={15} />Bộ lọc</div>
      <SelectFilter label="Khu vực" value={city} options={cities} onChange={setCity} />
      <SelectFilter label="Hạng sao" value={stars} options={['2 sao', '3 sao', '4 sao', '5 sao']} onChange={setStars} />
      <label className="filter-field">
        <span>Chân trời dự báo</span>
        <div className="filter-select">
          <select value={horizon} onChange={(event) => setHorizon(event.target.value)}>
            <option value="3 tháng">3 tháng tới</option>
            <option value="6 tháng">6 tháng tới</option>
          </select>
          <ChevronDown size={14} />
        </div>
      </label>
      <div className="filter-count">{scopedRecords.length} bản ghi vận hành</div>
    </div>
    <div className="metric-strip">
      <Metric
        label={`Doanh thu dự báo (${horizon})`}
        value={forecast.ready ? compactRevenue(forecast.projectedTotalRevenue) : '—'}
        note={forecast.ready ? (forecast.trend === 'up' ? 'Xu hướng tăng trưởng' : forecast.trend === 'down' ? 'Xu hướng giảm nhẹ' : 'Xu hướng ổn định') : 'Cần tối thiểu 3 tháng dữ liệu'}
      />
      <Metric
        label="Công suất dự báo TB"
        value={forecast.ready ? `${forecast.projectedAvgOccupancy}%` : '—'}
        note="Trung bình giai đoạn dự báo"
      />
      <Metric
        label="RevPAR dự báo TB"
        value={forecast.ready ? `${money(forecast.projectedAvgRevpar)} ₫` : '—'}
        note={`Độ khớp mô hình R² = ${forecast.rSquared}`}
      />
      <Metric
        label="Tháng cao điểm / thấp điểm"
        value={seasonality.peakMonth ? `${seasonality.peakMonth.month}` : '—'}
        note={seasonality.peakMonth && seasonality.lowMonth ? `Cao điểm ${seasonality.peakMonth.seasonalityIndex}% · Thấp nhất ${seasonality.lowMonth.month} (${seasonality.lowMonth.seasonalityIndex}%)` : 'Chưa đủ dữ liệu mùa vụ'}
      />
    </div>
    <div className="dashboard-grid">
      <Panel title="Dự báo doanh thu theo tháng" subtitle="Đường liền: thực tế · Đường nét đứt: dự báo hồi quy tuyến tính (OLS)" className="panel-large">
        {forecast.ready ? (
          <div className="chart-area tall-chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={forecast.series} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#edf0f5" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} />
                <YAxis tickFormatter={compactRevenue} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={44} />
                <Tooltip content={<ChartTooltip />} />
                <Legend />
                <Line type="monotone" dataKey="actualRevenue" name="Doanh thu thực tế" stroke="#3268e9" strokeWidth={2.5} dot={{ r: 3 }} connectNulls={false} />
                <Line type="monotone" dataKey="forecastRevenue" name="Doanh thu dự báo" stroke="#df9a43" strokeWidth={2.5} strokeDasharray="6 4" dot={{ r: 3 }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : <EmptyData>Cần ít nhất 3 tháng dữ liệu vận hành để xây dựng mô hình dự báo.</EmptyData>}
      </Panel>
      <Panel title="Chỉ số mùa vụ theo tháng (Seasonality Index)" subtitle="100% = trung bình năm · ≥110%: Cao điểm · <90%: Thấp điểm">
        {seasonality.monthly.length ? (
          <div className="chart-area tall-chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={seasonality.monthly} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#edf0f5" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} />
                <YAxis tickFormatter={(value) => `${value}%`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={38} />
                <ReferenceLine y={100} stroke="#64748b" strokeDasharray="4 4" />
                <Tooltip formatter={(value, name, props) => [`${value}% (${props.payload.season})`, 'Chỉ số mùa vụ']} />
                <Bar dataKey="seasonalityIndex" name="Chỉ số mùa vụ" radius={[4, 4, 0, 0]}>
                  {seasonality.monthly.map((entry) => (
                    <Cell key={entry.month} fill={entry.seasonalityIndex >= 110 ? '#27a77a' : entry.seasonalityIndex < 90 ? '#e8795f' : '#5282e8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : <EmptyData>Chưa có dữ liệu để tính chỉ số mùa vụ.</EmptyData>}
      </Panel>
      <Panel title="Ma trận nhiệt công suất phòng (Khu vực × Tháng)" subtitle="Tỷ lệ lấp đầy (%) của top 10 khu vực theo doanh thu" className="panel-full">
        {seasonality.heatmap.rows.length ? (
          <div className="table-wrap">
            <table className="heatmap-table">
              <thead>
                <tr>
                  <th>KHU VỰC</th>
                  {seasonality.heatmap.months.map((m) => <th key={m}>{m.slice(5)}/{m.slice(2, 4)}</th>)}
                </tr>
              </thead>
              <tbody>
                {seasonality.heatmap.rows.map((row) => (
                  <tr key={row.city}>
                    <td><b>{row.city}</b></td>
                    {row.cells.map((cell) => (
                      <td key={cell.month} className={`heat-cell heat-${cell.level}`} title={cell.occupancy !== null ? `${row.city} (${cell.month}): Công suất ${cell.occupancy}% · RevPAR ${money(cell.revpar)} ₫` : 'Chưa có dữ liệu'}>
                        {cell.occupancy !== null ? `${cell.occupancy}%` : '—'}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <EmptyData>Chưa có dữ liệu vận hành theo khu vực để dựng ma trận nhiệt.</EmptyData>}
      </Panel>
    </div>
  </>;
}

function RevenueOptimizerPage() {
  const { hotels, cities, priceRecords, performanceRecords } = useHotelData();
  const [selectedHotelId, setSelectedHotelId] = useState('ALL');
  const [elasticity, setElasticity] = useState(-1.2);
  const [gradeFilter, setGradeFilter] = useState('Tất cả');
  const [cityFilter, setCityFilter] = useState('Tất cả');
  const [scoreQuery, setScoreQuery] = useState('');

  const kpis = useMemo(() => calculateHotelKpis(performanceRecords), [performanceRecords]);
  const anomalies = useMemo(() => detectPriceAnomalies(priceRecords), [priceRecords]);

  const targetMetrics = useMemo(() => {
    if (selectedHotelId === 'ALL') {
      const totalRev = kpis.reduce((sum, item) => sum + item.revenue, 0);
      const totalSold = kpis.reduce((sum, item) => sum + item.roomsSold, 0);
      const totalAvail = kpis.reduce((sum, item) => sum + item.roomsAvailable, 0);
      const avgMonthlyAvail = kpis.length
        ? Math.round(kpis.reduce((sum, item) => sum + (item.roomsAvailable / Math.max(1, item.monthsTracked)), 0))
        : 0;
      return {
        label: 'Toàn bộ danh mục khách sạn',
        baseAdr: totalSold > 0 ? Math.round(totalRev / totalSold) : 0,
        baseOccupancy: totalAvail > 0 ? Number(((totalSold / totalAvail) * 100).toFixed(1)) : 0,
        roomsAvailable: Math.round(avgMonthlyAvail / 30) || 100,
      };
    }

    const found = kpis.find((item) => String(item.hotelId) === String(selectedHotelId));
    if (!found) return { label: 'Chưa có dữ liệu', baseAdr: 0, baseOccupancy: 0, roomsAvailable: 0 };
    const dailyRooms = Math.max(1, Math.round((found.roomsAvailable / Math.max(1, found.monthsTracked)) / 30));
    return {
      label: found.hotel,
      baseAdr: found.adr,
      baseOccupancy: found.occupancy,
      roomsAvailable: dailyRooms,
    };
  }, [kpis, selectedHotelId]);

  const curve = useMemo(
    () => buildElasticityCurve({ ...targetMetrics, elasticity, nights: 30 }),
    [targetMetrics, elasticity],
  );
  const scenarios = useMemo(
    () => buildStressTestScenarios({ ...targetMetrics, elasticity, nights: 30 }),
    [targetMetrics, elasticity],
  );
  const healthScores = useMemo(
    () => buildHotelHealthScores({ hotels, priceRecords, performanceRecords, anomalies }),
    [hotels, priceRecords, performanceRecords, anomalies],
  );

  const filteredScores = useMemo(() => healthScores.filter((item) =>
    (gradeFilter === 'Tất cả' || `Hạng ${item.grade}` === gradeFilter) &&
    (cityFilter === 'Tất cả' || item.city === cityFilter) &&
    item.hotel.toLowerCase().includes(scoreQuery.trim().toLowerCase())), [healthScores, gradeFilter, cityFilter, scoreQuery]);

  const exportHealthCsv = () => {
    exportCsv(filteredScores.map((item, idx) => ({
      rank: idx + 1,
      hotel: item.hotel,
      city: item.city,
      stars: item.stars || '',
      totalScore: item.totalScore,
      grade: item.grade,
      revparScore: item.revparScore,
      occupancyScore: item.occupancyScore,
      momentumScore: item.momentumScore,
      pricingScore: item.pricingScore,
      adr: item.adr,
      occupancy: item.occupancy,
      revpar: item.revpar,
    })), 'hotel-bi-health-score.csv');
  };

  return <>
    <PageHeading
      eyebrow="REVENUE MANAGEMENT LAB (PRESCRIPTIVE BI)"
      title="Tối ưu giá động, Đa kịch bản & Sức khỏe BI"
      description="Tìm mức giá tối ưu P* theo độ co giãn cầu, kiểm thử 4 kịch bản rủi ro và chấm điểm sức khỏe kinh doanh toàn danh mục (0–100)."
      action={<button className="button button-outline" disabled={!filteredScores.length} onClick={exportHealthCsv}><Download size={15} />Xuất bảng điểm CSV</button>}
    />

    <div className="optimizer-controls-bar">
      <label className="filter-field">
        <span>Đối tượng tối ưu</span>
        <div className="filter-select">
          <select value={selectedHotelId} onChange={(event) => setSelectedHotelId(event.target.value)}>
            <option value="ALL">Toàn danh mục ({kpis.length} KS)</option>
            {kpis.map((item) => <option key={item.hotelId} value={item.hotelId}>{item.hotel} ({item.city})</option>)}
          </select>
          <ChevronDown size={14} />
        </div>
      </label>

      <label className="optimizer-slider-field">
        <span>Độ co giãn cầu theo giá (ε): <b>{elasticity.toFixed(1)}</b></span>
        <input
          type="range"
          min="-2.5"
          max="-0.4"
          step="0.1"
          value={elasticity}
          onChange={(event) => setElasticity(Number(event.target.value))}
        />
      </label>

      <div className="optimizer-presets">
        <button type="button" className={elasticity === -0.7 ? 'active' : ''} onClick={() => setElasticity(-0.7)}>Cao điểm (-0.7)</button>
        <button type="button" className={elasticity === -1.2 ? 'active' : ''} onClick={() => setElasticity(-1.2)}>Tiêu chuẩn (-1.2)</button>
        <button type="button" className={elasticity === -1.8 ? 'active' : ''} onClick={() => setElasticity(-1.8)}>Nhạy cảm giá (-1.8)</button>
      </div>
    </div>

    <div className="metric-strip">
      <Metric
        label="Giá tối ưu đề xuất (P*)"
        value={curve.ready ? `${money(curve.optimal.price)} ₫` : '—'}
        note={curve.ready ? `So với ADR hiện tại ${money(curve.baseline.price)} ₫ (${curve.optimal.label})` : 'Chưa có dữ liệu vận hành'}
      />
      <Metric
        label="RevPAR tại P*"
        value={curve.ready ? `${money(curve.optimal.revpar)} ₫` : '—'}
        note={curve.ready ? `${curve.revparUpliftPercent >= 0 ? '+' : ''}${curve.revparUpliftPercent}% so với hiện tại` : '—'}
      />
      <Metric
        label="Công suất dự kiến tại P*"
        value={curve.ready ? `${curve.optimal.occupancy}%` : '—'}
        note={curve.ready ? `Hiện tại: ${curve.baseline.occupancy}%` : '—'}
      />
      <Metric
        label="Chênh lệch doanh thu / 30 ngày"
        value={curve.ready ? `${curve.monthlyRevenueGain >= 0 ? '+' : ''}${compactRevenue(curve.monthlyRevenueGain)}` : '—'}
        note={targetMetrics.label}
      />
    </div>

    <div className="dashboard-grid">
      <Panel
        title="Đường cong tối ưu hóa giá phòng (Price Elasticity Curve)"
        subtitle="Đường xanh: RevPAR theo mức điều chỉnh giá (-30% đến +30%) · Đường cam: Công suất dự kiến (%)"
        className="panel-large"
      >
        {curve.ready ? (
          <div className="chart-area tall-chart">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={curve.points} margin={{ top: 12, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="#edf0f5" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} interval={2} />
                <YAxis yAxisId="left" tickFormatter={(v) => `${(v / 1000000).toFixed(1)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={44} />
                <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={38} />
                <ReferenceLine yAxisId="left" x="0%" stroke="#64748b" strokeDasharray="4 4" />
                <ReferenceLine yAxisId="left" x={curve.optimal.label} stroke="#27a77a" strokeWidth={2} strokeDasharray="3 3" />
                <Tooltip
                  formatter={(value, name) => name === 'Công suất (%)' ? [`${value}%`, name] : [`${money(value)} ₫`, name]}
                  labelFormatter={(label) => `Điều chỉnh giá: ${label}`}
                />
                <Legend />
                <Bar yAxisId="left" dataKey="revpar" name="RevPAR dự kiến" fill="#3268e9" radius={[3, 3, 0, 0]} barSize={14}>
                  {curve.points.map((pt) => (
                    <Cell key={pt.label} fill={pt.deltaPct === curve.optimal.deltaPct ? '#27a77a' : pt.deltaPct === 0 ? '#64748b' : '#5282e8'} />
                  ))}
                </Bar>
                <Line yAxisId="right" type="monotone" dataKey="occupancy" name="Công suất (%)" stroke="#df9a43" strokeWidth={2.5} dot={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        ) : <EmptyData>Chưa có dữ liệu vận hành để dựng đường cong co giãn giá.</EmptyData>}
      </Panel>

      <Panel
        title="Kiểm thử đa kịch bản rủi ro (Stress-Testing)"
        subtitle="So sánh 4 kịch bản kinh doanh 30 ngày & quy đổi năm"
        action={scenarios.length ? <button type="button" className="button button-outline" onClick={() => exportCsv(scenarios, 'hotel-bi-stress-test.csv')}><Download size={14} />CSV</button> : null}
      >
        {scenarios.length ? (
          <div className="scenario-stress-list">
            {scenarios.map((sc) => (
              <div key={sc.id} className={`stress-card tone-${sc.tone}`}>
                <div className="stress-card-head">
                  <b>{sc.name}</b>
                  <span className={`stress-delta ${sc.deltaPercent > 0 ? 'up' : sc.deltaPercent < 0 ? 'down' : 'flat'}`}>
                    {sc.deltaPercent > 0 ? '+' : ''}{sc.deltaPercent}%
                  </span>
                </div>
                <div className="stress-card-metrics">
                  <div><span>ADR</span><b>{money(sc.adr)} ₫</b></div>
                  <div><span>Công suất</span><b>{sc.occupancy}%</b></div>
                  <div><span>RevPAR</span><b>{money(sc.revpar)} ₫</b></div>
                  <div><span>DT 30 ngày</span><b>{compactRevenue(sc.revenue30d)}</b></div>
                </div>
              </div>
            ))}
          </div>
        ) : <EmptyData>Chưa có dữ liệu để kiểm thử kịch bản.</EmptyData>}
      </Panel>
    </div>

    <Panel
      title="Bảng Chấm điểm Sức khỏe Kinh doanh (Hotel BI Health Score 0–100)"
      subtitle="Tổng hợp 4 trụ cột: RevPAR (35đ) · Công suất (25đ) · Tăng trưởng doanh thu (20đ) · Kỷ luật định giá (20đ)"
      className="panel-full"
    >
      <div className="filter-bar health-filters">
        <div className="filter-title"><Filter size={15} />Lọc xếp hạng</div>
        <SelectFilter label="Xếp hạng" value={gradeFilter} options={['Hạng S', 'Hạng A', 'Hạng B', 'Hạng C']} onChange={setGradeFilter} />
        <SelectFilter label="Khu vực" value={cityFilter} options={cities} onChange={setCityFilter} />
        <label className="table-search"><Search size={14} /><input value={scoreQuery} onChange={(e) => setScoreQuery(e.target.value)} placeholder="Tìm khách sạn..." /></label>
        <div className="filter-count">{filteredScores.length} khách sạn</div>
      </div>

      {filteredScores.length ? (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>KHÁCH SẠN</th>
                <th>KHU VỰC</th>
                <th>REVPAR (35)</th>
                <th>CÔNG SUẤT (25)</th>
                <th>TĂNG TRƯỞNG (20)</th>
                <th>KỶ LUẬT GIÁ (20)</th>
                <th>ĐIỂM SỨC KHỎE</th>
                <th>HẠNG</th>
              </tr>
            </thead>
            <tbody>
              {filteredScores.map((item, idx) => (
                <tr key={item.hotelId}>
                  <td>{idx + 1}</td>
                  <td><Link to={`/hotels/${item.hotelId}`} className="copilot-hotel-link"><b>{item.hotel}</b></Link></td>
                  <td>{item.city}{item.stars ? ` · ${item.stars}★` : ''}</td>
                  <td>{item.revparScore}/35</td>
                  <td>{item.occupancyScore}/25</td>
                  <td>{item.momentumScore}/20 <small className="health-sub">({item.growthPercent > 0 ? '+' : ''}{item.growthPercent}%)</small></td>
                  <td>{item.pricingScore}/20</td>
                  <td>
                    <div className="health-bar-wrap">
                      <div className="health-bar"><span className={`grade-${item.grade}`} style={{ width: `${item.totalScore}%` }} /></div>
                      <b>{item.totalScore}</b>
                    </div>
                  </td>
                  <td><span className={`grade-badge grade-${item.grade}`}>Hạng {item.grade}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <EmptyData>Chưa có dữ liệu vận hành để chấm điểm sức khỏe khách sạn.</EmptyData>}
    </Panel>
  </>;
}

function PriceAnomalyAnalysis() {
  const { priceRecords, performanceRecords } = useHotelData();
  const navigate = useNavigate();
  const [city, setCity] = useState('Tất cả');
  const [direction, setDirection] = useState('Tất cả');
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const anomalies = useMemo(() => detectPriceAnomalies(priceRecords), [priceRecords]);
  const marketPositions = useMemo(
    () => buildPricePositionData(priceRecords, performanceRecords),
    [priceRecords, performanceRecords],
  );
  const anomalyCities = [...new Set(anomalies.map((item) => item.city).filter(Boolean))].sort();
  const filtered = anomalies.filter((item) =>
    (city === 'Tất cả' || item.city === city) &&
    (direction === 'Tất cả' ||
      (direction === 'Cao hơn thị trường' && item.direction === 'high') ||
      (direction === 'Thấp hơn thị trường' && item.direction === 'low')) &&
    item.hotel.toLowerCase().includes(query.trim().toLowerCase()));
  const highCount = anomalies.filter((item) => item.direction === 'high').length;
  const lowCount = anomalies.filter((item) => item.direction === 'low').length;
  const chartData = marketPositions.filter((item) =>
    (city === 'Tất cả' || item.city === city) &&
    (!query.trim() || item.hotel.toLowerCase().includes(query.trim().toLowerCase())) &&
    (direction === 'Tất cả' ||
      (direction === 'Cao hơn thị trường' && item.deviationPercent >= 30) ||
      (direction === 'Thấp hơn thị trường' && item.deviationPercent <= -30)));
  const rows = filtered.slice((page - 1) * 10, page * 10);
  const exportRows = filtered.map((item) => ({
    hotel: item.hotel,
    city: item.city,
    stars: item.stars || '',
    roomType: item.roomType,
    stayDate: item.stayDate || '',
    observedPrice: item.price,
    peerMedian: item.benchmark,
    deviationPercent: item.deviationPercent,
    peers: item.peerCount,
    source: item.source || '',
  }));

  return <>
    <PageHeading
      eyebrow="PHÂN TÍCH CHẤT LƯỢNG GIÁ"
      title="Phát hiện giá phòng bất thường"
      description="Tìm snapshot lệch đáng kể so với giá trung vị của khách sạn cùng khu vực, hạng sao, loại phòng và ngày lưu trú."
      action={<button className="button button-outline" disabled={!filtered.length} onClick={() => exportCsv(exportRows, 'hotel-bi-bat-thuong-gia.csv')}><Download size={15} />Xuất danh sách</button>}
    />
    <div className="metric-strip">
      <Metric label="Tổng bất thường" value={money(anomalies.length)} note="Lệch ít nhất 30% so với đối chứng" />
      <Metric label="Giá cao hơn thị trường" value={money(highCount)} note="Cần xác minh trước khi điều chỉnh" />
      <Metric label="Giá thấp hơn thị trường" value={money(lowCount)} note="Kiểm tra ưu đãi hoặc lỗi dữ liệu" />
      <Metric label="Đang hiển thị" value={money(filtered.length)} note="Sau khi áp dụng bộ lọc" />
    </div>
    <div className="formula-note anomaly-method">
      <span className="formula-icon"><Activity size={17} /></span>
      <div>
        <b>Phương pháp đối chiếu</b>
        <span>Mỗi snapshot mới nhất của khách sạn được so với trung vị của tối thiểu 3 khách sạn khác cùng phân khúc. Mức lệch từ 30% trở lên được gắn cờ; đây là tín hiệu cần kiểm tra, không phải kết luận giá sai.</span>
      </div>
    </div>
    <Panel
      title="Bản đồ vị thế giá & công suất"
      subtitle="Mỗi điểm là một snapshot có nhóm đối chứng; điểm lớn thể hiện doanh thu tổng hợp cao hơn"
      className="position-panel"
    >
      {chartData.length ? (
        <>
          <div className="position-legend">
            <span><i className="position-dot normal" />Trong ngưỡng</span>
            <span><i className="position-dot high" />Giá cao bất thường</span>
            <span><i className="position-dot low" />Giá thấp bất thường</span>
            <span className="position-legend-note">Đường ngang: công suất 70% · Đường dọc: trung vị thị trường</span>
          </div>
          <div className="position-chart">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 14, right: 20, bottom: 12, left: 3 }}>
                <ReferenceArea x1={-30} x2={30} y1={70} y2={100} fill="#eaf7f2" fillOpacity={0.75} />
                <CartesianGrid stroke="#e9eef5" strokeDasharray="3 5" />
                <XAxis
                  type="number"
                  dataKey="deviationPercent"
                  name="Lệch giá"
                  domain={['dataMin - 10', 'dataMax + 10']}
                  tickFormatter={(value) => `${value}%`}
                  tick={{ fill: '#8b98aa', fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                  label={{ value: 'Chênh lệch giá so với đối chứng (%)', position: 'insideBottom', offset: -5, fill: '#8794a5', fontSize: 10 }}
                />
                <YAxis
                  type="number"
                  dataKey="occupancy"
                  name="Công suất"
                  domain={[0, 100]}
                  tickFormatter={(value) => `${value}%`}
                  tick={{ fill: '#8b98aa', fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                  width={43}
                />
                <ZAxis type="number" dataKey="revenue" range={[65, 360]} />
                <ReferenceLine x={0} stroke="#64748b" strokeDasharray="4 4" />
                <ReferenceLine x={30} stroke="#e8795f" strokeDasharray="4 4" />
                <ReferenceLine x={-30} stroke="#e6ae4b" strokeDasharray="4 4" />
                <ReferenceLine y={70} stroke="#28a17b" strokeDasharray="4 4" />
                <Tooltip cursor={{ strokeDasharray: '3 3' }} content={<PricePositionTooltip />} />
                <Scatter
                  data={chartData}
                  fill="#5282e8"
                  fillOpacity={0.78}
                  stroke="#fff"
                  strokeWidth={1.5}
                  style={{ cursor: 'pointer' }}
                  onClick={(point) => {
                    const hotelId = point?.hotelId ?? point?.payload?.hotelId;
                    if (hotelId) navigate(`/hotels/${hotelId}`);
                  }}
                >
                  {chartData.map((item) => (
                    <Cell
                      key={`${item.id}-${item.hotelId}-${item.roomType}-${item.stayDate || 'none'}`}
                      fill={item.deviationPercent >= 30 ? '#e8795f' : item.deviationPercent <= -30 ? '#e6ae4b' : '#5282e8'}
                    />
                  ))}
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </>
      ) : <EmptyData>Biểu đồ cần có dữ liệu giá so sánh và dữ liệu công suất theo khách sạn.</EmptyData>}
    </Panel>
    <div className="filter-bar anomaly-filters">
      <div className="filter-title"><Filter size={15} />Lọc tín hiệu</div>
      <SelectFilter label="Khu vực" value={city} options={anomalyCities} onChange={(value) => { setCity(value); setPage(1); }} />
      <SelectFilter label="Hướng chênh lệch" value={direction} options={['Cao hơn thị trường', 'Thấp hơn thị trường']} onChange={(value) => { setDirection(value); setPage(1); }} />
      <label className="table-search"><Search size={14} /><input value={query} onChange={(event) => { setQuery(event.target.value); setPage(1); }} placeholder="Tìm khách sạn..." /></label>
      <div className="filter-count">{filtered.length} tín hiệu</div>
    </div>
    <Panel title="Snapshot cần xác minh" subtitle="Giá quan sát được so với trung vị peer group cùng điều kiện">
      <div className="table-wrap">
        <table>
          <thead><tr><th>KHÁCH SẠN</th><th>KHU VỰC / HẠNG</th><th>LOẠI PHÒNG</th><th>NGÀY LƯU TRÚ</th><th>GIÁ GHI NHẬN</th><th>TRUNG VỊ ĐỐI CHỨNG</th><th>CHÊNH LỆCH</th><th>ĐỐI CHỨNG</th><th>NGUỒN</th></tr></thead>
          <tbody>{rows.map((item) => (
            <tr key={`${item.id}-${item.hotelId}-${item.roomType}-${item.stayDate || 'none'}`}>
              <td><b>{item.hotel}</b></td>
              <td>{item.city || '—'}{item.stars ? ` · ${item.stars} sao` : ''}</td>
              <td>{item.roomType || '—'}</td>
              <td>{item.stayDate || 'Không ghi nhận'}</td>
              <td className="money-cell">{money(item.price)} ₫</td>
              <td>{money(item.benchmark)} ₫</td>
              <td><span className={`anomaly-pill ${item.direction}`}>{item.deviationPercent > 0 ? '+' : ''}{item.deviationPercent}% · {item.direction === 'high' ? 'cao' : 'thấp'}</span></td>
              <td>{item.peerCount} khách sạn</td>
              <td>{item.sourceUrl ? <a className="anomaly-source" href={item.sourceUrl} target="_blank" rel="noreferrer">Xem nguồn</a> : displaySource(item.source) || '—'}</td>
            </tr>
          ))}</tbody>
        </table>
        {rows.length === 0 && <EmptyData>{anomalies.length
          ? 'Không có tín hiệu nào khớp bộ lọc.'
          : 'Chưa tìm thấy giá lệch từ 30% trở lên; có thể nhóm so sánh chưa đủ khách sạn đối chứng.'}</EmptyData>}
      </div>
      <Pagination page={page} total={filtered.length} onChange={setPage} />
    </Panel>
  </>;
}

function RevenueAnalysis() {
  const { hotels: catalogHotels, cities, performanceRecords } = useHotelData();
  const [city, setCity] = useState('Tất cả');
  const [stars, setStars] = useState('Tất cả');
  const [period, setPeriod] = useState('Tất cả');
  const filteredRecords = useMemo(
    () => filterPerformanceRecords(performanceRecords, catalogHotels, { city, stars, period, reportYear: DASHBOARD_YEAR }),
    [performanceRecords, catalogHotels, city, stars, period],
  );
  const { total, monthly, hotels } = summarizePerformance(filteredRecords);
  const topHotels = [...hotels].sort((first, second) => second.revenue - first.revenue).slice(0, 10);
  const pareto = useMemo(() => buildParetoAnalysis(hotels), [hotels]);
  const paretoChartData = pareto.items.slice(0, 15).map((item) => ({
    ...item,
    shortName: item.hotel.length > 16 ? `${item.hotel.slice(0, 15)}…` : item.hotel,
  }));
  const averageMonthlyRevenue = monthly.length ? total.revenue / monthly.length : 0;

  return <>
    <PageHeading
      eyebrow="PHÂN TÍCH DOANH THU"
      title="Tổng quan doanh thu"
      description={showEstimateLabels ? 'Dữ liệu doanh thu ước tính để minh họa, không phải số liệu vận hành thực.' : 'Tổng hợp doanh thu phòng theo tháng, khu vực và phân khúc khách sạn.'}
      action={<button className="button button-outline" disabled={!hotels.length} onClick={() => exportCsv(hotels.map((item) => ({ hotel: item.hotel, city: item.city, revenue: item.revenue, roomsSold: item.roomsSold, roomsAvailable: item.roomsAvailable, adr: Math.round(item.adr), occupancy: Number(item.occupancy.toFixed(1)), revpar: Math.round(item.revpar) })), 'hotel-bi-doanh-thu.csv')}><Download size={15} />Xuất dữ liệu</button>}
    />
    <div className="filter-bar">
      <div className="filter-title"><Filter size={15} />Bộ lọc</div>
      <SelectFilter label="Khu vực" value={city} options={cities} onChange={setCity} />
      <SelectFilter label="Hạng sao" value={stars} options={['2 sao', '3 sao', '4 sao', '5 sao']} onChange={setStars} />
      <SelectFilter label="Khoảng thời gian" value={period} options={['3 tháng qua', '6 tháng qua', '12 tháng qua', `Năm ${DASHBOARD_YEAR}`]} onChange={setPeriod} />
      <div className="filter-count">{filteredRecords.length} bản ghi</div>
    </div>
    <div className="metric-strip">
      <Metric label="Tổng doanh thu" value={filteredRecords.length ? compactRevenue(total.revenue) : '—'} note={period === 'Tất cả' ? 'Toàn bộ dữ liệu lọc' : period} />
      <Metric label="Doanh thu trung bình / tháng" value={monthly.length ? compactRevenue(averageMonthlyRevenue) : '—'} note="Theo tháng có dữ liệu" />
      <Metric label="Đêm phòng đã bán" value={filteredRecords.length ? money(total.roomsSold) : '—'} note="Room-night" />
      <Metric label="Khách sạn có dữ liệu" value={String(hotels.length)} note="Cơ sở trong báo cáo" />
    </div>
    <div className="dashboard-grid">
      <Panel title="Doanh thu theo tháng" subtitle="Tổng doanh thu phòng · VNĐ" className="panel-large">
        {monthly.length ? <div className="chart-area tall-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={monthly}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={compactRevenue} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={44} /><Tooltip content={<ChartTooltip />} /><Line dataKey="revenue" name="Doanh thu phòng" stroke="#3268e9" strokeWidth={2.5} dot={{ r: 3 }} /></LineChart></ResponsiveContainer></div> : <EmptyData>Chưa có dữ liệu doanh thu phòng.</EmptyData>}
      </Panel>
      <Panel title="Top khách sạn theo doanh thu" subtitle="Tổng doanh thu trong kỳ">
        {topHotels.length ? <div className="top-hotel-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={topHotels} layout="vertical" margin={{ left: 5, right: 12, top: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" horizontal={false} /><XAxis type="number" axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 10 }} tickFormatter={compactRevenue} /><YAxis type="category" dataKey="hotel" axisLine={false} tickLine={false} tick={{ fill: '#626d80', fontSize: 10 }} width={108} /><Tooltip formatter={(value) => [`${money(value)} ₫`, 'Doanh thu phòng']} /><Bar dataKey="revenue" fill="#4d7cf3" radius={[0, 4, 4, 0]} barSize={12} /></BarChart></ResponsiveContainer></div> : <EmptyData>Chưa có dữ liệu khách sạn.</EmptyData>}
      </Panel>
      <Panel
        title="Phân tích Pareto 80/20 (Phân loại ABC doanh thu)"
        subtitle={pareto.items.length ? `Nhóm A: ${pareto.summary.groupACount} khách sạn (${pareto.summary.groupAPercent}% danh mục) đóng góp ${pareto.summary.groupARevenueShare}% doanh thu · Nhóm B: ${pareto.summary.groupBCount} · Nhóm C: ${pareto.summary.groupCCount}` : 'Xác định nhóm khách sạn tạo ra 80% doanh thu'}
        className="panel-full"
      >
        {paretoChartData.length ? (
          <div className="chart-area tall-chart">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={paretoChartData} margin={{ top: 10, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid stroke="#edf0f5" vertical={false} />
                <XAxis dataKey="shortName" tick={{ fontSize: 9, fill: '#626d80' }} angle={-20} textAnchor="end" height={46} axisLine={false} tickLine={false} />
                <YAxis yAxisId="left" tickFormatter={compactRevenue} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={44} />
                <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tickFormatter={(value) => `${value}%`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={38} />
                <ReferenceLine yAxisId="right" y={80} stroke="#e8795f" strokeDasharray="4 4" />
                <Tooltip formatter={(value, name) => name === 'Tích lũy (%)' ? [`${value}%`, name] : [`${money(value)} ₫`, name]} />
                <Legend />
                <Bar yAxisId="left" dataKey="revenue" name="Doanh thu" radius={[4, 4, 0, 0]} barSize={24}>
                  {paretoChartData.map((entry) => (
                    <Cell key={entry.hotelId} fill={entry.abcClass === 'A' ? '#3268e9' : entry.abcClass === 'B' ? '#27a77a' : '#9ba6b5'} />
                  ))}
                </Bar>
                <Line yAxisId="right" type="monotone" dataKey="cumulativePercent" name="Tích lũy (%)" stroke="#df9a43" strokeWidth={2.5} dot={{ r: 3 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        ) : <EmptyData>Chưa có dữ liệu doanh thu để phân tích Pareto.</EmptyData>}
      </Panel>
    </div>
  </>;
}
function Metric({ label, value, note }) { return <div className="metric-card"><span>{label}</span><b>{value}</b><small>{note}</small></div>; }

function Performance() {
  const { hotels: catalogHotels, cities, performanceRecords } = useHotelData();
  const [city, setCity] = useState('Tất cả');
  const [stars, setStars] = useState('Tất cả');
  const [period, setPeriod] = useState('Tất cả');
  const filteredRecords = useMemo(
    () => filterPerformanceRecords(performanceRecords, catalogHotels, { city, stars, period, reportYear: DASHBOARD_YEAR }),
    [performanceRecords, catalogHotels, city, stars, period],
  );
  const { total, monthly, hotels } = summarizePerformance(filteredRecords);
  const topHotels = [...hotels].sort((first, second) => second.revpar - first.revpar).slice(0, 10);

  return <>
    <PageHeading
      eyebrow="HIỆU QUẢ KINH DOANH"
      title="Hiệu quả vận hành"
      description={showEstimateLabels ? 'Các chỉ số ước tính để minh họa; cần dữ liệu vận hành thực để xác minh.' : 'Theo dõi ADR, công suất phòng và RevPAR theo tháng, khu vực và hạng sao.'}
      action={<button className="button button-outline" disabled={!hotels.length} onClick={() => exportCsv(hotels.map((item) => ({ hotel: item.hotel, city: item.city, adr: Math.round(item.adr), occupancy: Number(item.occupancy.toFixed(1)), revpar: Math.round(item.revpar), revenue: item.revenue })), 'hotel-bi-hieu-qua-van-hanh.csv')}><Download size={15} />Xuất dữ liệu</button>}
    />
    <div className="filter-bar">
      <div className="filter-title"><Filter size={15} />Bộ lọc</div>
      <SelectFilter label="Khu vực" value={city} options={cities} onChange={setCity} />
      <SelectFilter label="Hạng sao" value={stars} options={['2 sao', '3 sao', '4 sao', '5 sao']} onChange={setStars} />
      <SelectFilter label="Khoảng thời gian" value={period} options={['3 tháng qua', '6 tháng qua', '12 tháng qua', `Năm ${DASHBOARD_YEAR}`]} onChange={setPeriod} />
      <div className="filter-count">{filteredRecords.length} bản ghi</div>
    </div>
    <div className="metric-strip">
      <Metric label="ADR bình quân" value={filteredRecords.length ? `${money(Math.round(total.adr))} ₫` : '—'} note="Doanh thu / đêm phòng đã bán" />
      <Metric label="Công suất phòng" value={filteredRecords.length ? `${total.occupancy.toFixed(1)}%` : '—'} note="Đêm phòng đã bán / khả dụng" />
      <Metric label="RevPAR bình quân" value={filteredRecords.length ? `${money(Math.round(total.revpar))} ₫` : '—'} note="Doanh thu / đêm phòng khả dụng" />
      <Metric label="Tổng doanh thu" value={filteredRecords.length ? compactRevenue(total.revenue) : '—'} note={period === 'Tất cả' ? 'Toàn bộ dữ liệu lọc' : period} />
    </div>
    <div className="formula-note"><span className="formula-icon"><Target size={17} /></span><div><b>Cách tính các chỉ số</b><span>ADR = Doanh thu phòng / Số phòng đã bán · Occupancy = Phòng đã bán / Phòng sẵn có × 100% · RevPAR = Doanh thu phòng / Phòng sẵn có</span></div></div>
    <div className="dashboard-grid">
      <Panel title="Xu hướng ADR & RevPAR" subtitle="Theo tháng · VNĐ">
        {monthly.length ? <div className="chart-area medium-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={monthly}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={(value) => `${(value / 1000000).toFixed(0)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={38} /><Tooltip content={<ChartTooltip />} /><Legend /><Line dataKey="adr" name="ADR" stroke="#3268e8" strokeWidth={2.5} dot={false} /><Line dataKey="revpar" name="RevPAR" stroke="#27a77a" strokeWidth={2.5} dot={false} /></LineChart></ResponsiveContainer></div> : <EmptyData>Chưa có dữ liệu hiệu quả kinh doanh.</EmptyData>}
      </Panel>
      <Panel title="Công suất phòng" subtitle="Đêm phòng đã bán / khả dụng">
        {monthly.length ? <div className="chart-area medium-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={monthly}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis domain={[0, 100]} tickFormatter={(value) => `${value}%`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={38} /><Tooltip formatter={(value) => [`${Number(value).toFixed(1)}%`, 'Công suất']} /><Bar dataKey="occupancy" name="Công suất phòng" fill="#7298f5" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div> : <EmptyData>Chưa có dữ liệu công suất phòng.</EmptyData>}
      </Panel>
      <Panel title="Top khách sạn theo RevPAR" subtitle="Doanh thu trên đêm phòng khả dụng" className="panel-full">
        {topHotels.length ? <div className="top-hotel-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={topHotels} layout="vertical" margin={{ left: 5, right: 12, top: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" horizontal={false} /><XAxis type="number" tickFormatter={(value) => `${(value / 1000000).toFixed(0)}tr`} axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 10 }} /><YAxis type="category" dataKey="hotel" axisLine={false} tickLine={false} tick={{ fill: '#626d80', fontSize: 10 }} width={108} /><Tooltip formatter={(value) => [`${money(Math.round(value))} ₫`, 'RevPAR']} /><Bar dataKey="revpar" fill="#27a77a" radius={[0, 4, 4, 0]} barSize={12} /></BarChart></ResponsiveContainer></div> : <EmptyData>Chưa có dữ liệu để xếp hạng.</EmptyData>}
      </Panel>
    </div>
  </>;
}

function InsightWorkbench({ role = 'user' }) {
  const { hotels, priceRecords, performanceRecords } = useHotelData();
  const insights = useMemo(
    () => buildSmartInsights(hotels, priceRecords, performanceRecords),
    [hotels, priceRecords, performanceRecords],
  );
  const dataQuality = useMemo(
    () => buildDataQualitySummary(priceRecords, hotels),
    [priceRecords, hotels],
  );
  const [selectedId, setSelectedId] = useState(null);
  const [targetOccupancy, setTargetOccupancy] = useState(75);
  const [targetPrice, setTargetPrice] = useState(0);
  const [watchlist, setWatchlist] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('hotel-bi-watchlist') || '[]');
    } catch {
      return [];
    }
  });

  const selectedHotel = hotels.find((hotel) => hotel.id === selectedId) || hotels[0] || null;
  const selectedInsight = insights.find((item) => item.hotelId === selectedHotel?.id) || null;

  useEffect(() => {
    if (selectedHotel) {
      setTargetPrice(selectedInsight?.targetPrice || selectedHotel.base || 0);
    }
  }, [selectedHotel?.id, selectedInsight?.targetPrice]);

  useEffect(() => {
    localStorage.setItem('hotel-bi-watchlist', JSON.stringify(watchlist));
  }, [watchlist]);

  const hotelPerformance = performanceRecords.filter((record) => record.hotelId === selectedHotel?.id);
  const roomsAvailable = hotelPerformance.length
    ? Math.round(hotelPerformance.reduce((sum, record) => sum + record.roomsAvailable, 0) / hotelPerformance.length)
    : 0;
  const totalHotelRevenue = hotelPerformance.reduce((sum, record) => sum + record.roomRevenue, 0);
  const totalHotelAvailable = hotelPerformance.reduce((sum, record) => sum + record.roomsAvailable, 0);
  const baselineRevenue = hotelPerformance.length ? Math.round(totalHotelRevenue / hotelPerformance.length) : 0;
  const baselineRevpar = totalHotelAvailable > 0 ? Math.round(totalHotelRevenue / totalHotelAvailable) : 0;
  const scenario = calculateRevenueScenario({
    price: targetPrice,
    roomsAvailable,
    occupancy: targetOccupancy,
    nights: 30,
    baselineRevenue,
    baselineRevpar,
  });

  const toggleWatchlist = (hotelId) => {
    setWatchlist((current) => current.includes(hotelId)
      ? current.filter((id) => id !== hotelId)
      : [...current, hotelId]);
  };

  return <>
    <PageHeading
      eyebrow={role === 'admin' ? 'TRUNG TÂM GIÁM SÁT' : 'QUYẾT ĐỊNH THÔNG MINH'}
      title={role === 'admin' ? 'AI vận hành & kiểm soát dữ liệu' : 'Tìm cơ hội & mô phỏng giá'}
      description={role === 'admin'
        ? 'Ưu tiên bất thường dữ liệu, công việc vận hành và các khách sạn cần can thiệp.'
        : 'So sánh vị thế giá, công suất và kịch bản doanh thu để xem xét tiếp theo.'}
      action={<span className="insight-status"><i />{insights.length} {role === 'admin' ? 'tín hiệu vận hành' : 'cơ hội được phát hiện'}</span>}
    />

    {role === 'admin' && (
      <div className="admin-control-strip">
        <Metric label="Bản ghi trùng" value={money(dataQuality.duplicateCount)} note="Cần kiểm tra trước khi phân tích" />
        <Metric label="Bản ghi thiếu dữ liệu" value={money(dataQuality.incompleteCount)} note="Thiếu khách sạn, giá hoặc ngày" />
        <Metric label="Cần can thiệp" value={money(insights.filter((item) => item.type === 'warning' || item.type === 'risk').length)} note="Công suất/rủi ro giá" />
        <Metric label="Cơ hội tăng giá" value={money(insights.filter((item) => item.type === 'growth').length)} note="Cần xác nhận trước khi áp dụng" />
      </div>
    )}

    <AiInsightsPanel role={role} />

    {insights.length > 0 ? (
      <div className="insight-grid">
        {insights.slice(0, 6).map((insight) => (
          <article className={`insight-card insight-${insight.type}`} key={insight.hotelId}>
            <div className="insight-card-top">
              <span className="insight-icon"><Activity size={17} /></span>
              <button
                type="button"
                className={`watchlist-button ${watchlist.includes(insight.hotelId) ? 'active' : ''}`}
                onClick={() => toggleWatchlist(insight.hotelId)}
                aria-label={watchlist.includes(insight.hotelId) ? 'Bỏ theo dõi' : 'Theo dõi khách sạn'}
              >
                <Star size={14} fill={watchlist.includes(insight.hotelId) ? 'currentColor' : 'none'} />
              </button>
            </div>
            <span className="insight-type">{insight.title}</span>
            <h3>{insight.hotel}</h3>
            <p>{insight.description}</p>
            <div className="insight-values">
              <div><span>Giá hiện tại</span><b>{insight.avgPrice ? `${compactMoney(insight.avgPrice)} ₫` : '—'}</b></div>
              <div><span>Giá đề xuất</span><b>{insight.targetPrice ? `${compactMoney(insight.targetPrice)} ₫` : '—'}</b></div>
              <div><span>Độ tin cậy</span><b>{insight.confidence}%</b></div>
            </div>
            <button className="text-button insight-open" type="button" onClick={() => setSelectedId(insight.hotelId)}>
              Mở mô phỏng
            </button>
          </article>
        ))}
      </div>
    ) : (
      <div className="panel insight-empty"><EmptyData>Chưa đủ dữ liệu giá hoặc vận hành để tạo tín hiệu thông minh.</EmptyData></div>
    )}

    <div className="scenario-grid">
      <Panel title="Mô phỏng giá & công suất" subtitle="Ước tính doanh thu 30 ngày trên khối phòng khả dụng trung bình">
        {selectedHotel ? (
          <>
            <label className="scenario-field">
              <span>Khách sạn</span>
              <select value={selectedHotel.id} onChange={(event) => setSelectedId(Number(event.target.value))}>
                {hotels.map((hotel) => <option key={hotel.id} value={hotel.id}>{hotel.name}</option>)}
              </select>
            </label>
            <div className="scenario-controls">
              <label>
                <span>Giá dự kiến: <b>{money(targetPrice)} ₫</b></span>
                <input type="range" min="0" max={Math.max(10000000, (selectedInsight?.targetPrice || selectedHotel.base || 0)* 2)} step="100000" value={targetPrice} onChange={(event) => setTargetPrice(Number(event.target.value))} />
              </label>
              <label>
                <span>Công suất mục tiêu: <b>{targetOccupancy}%</b></span>
                <input type="range" min="0" max="100" step="1" value={targetOccupancy} onChange={(event) => setTargetOccupancy(Number(event.target.value))} />
              </label>
            </div>
            <div className="scenario-result">
              <div>
                <span>Doanh thu dự kiến / 30 ngày</span>
                <b>{money(scenario.revenue)} ₫</b>
                {scenario.revenueDeltaPercent !== null && (
                  <small>{scenario.revenueDeltaPercent > 0 ? '+' : ''}{scenario.revenueDeltaPercent}% so với hiện tại</small>
                )}
              </div>
              <div>
                <span>RevPAR dự kiến</span>
                <b>{money(scenario.revpar)} ₫</b>
                {scenario.revparDelta !== null && (
                  <small>{scenario.revparDelta > 0 ? '+' : ''}{money(scenario.revparDelta)} ₫ vs hiện tại</small>
                )}
              </div>
              <div><span>Đêm phòng bán dự kiến</span><b>{money(scenario.soldRooms)}</b></div>
            </div>
            {!roomsAvailable && <div className="inline-warning">Chưa có dữ liệu phòng khả dụng; kết quả mô phỏng đang dùng 0 phòng.</div>}
          </>
        ) : <EmptyData />}
      </Panel>

      <Panel title="Danh sách theo dõi" subtitle="Lưu khách sạn quan trọng trên thiết bị này">
        {watchlist.length ? (
          <div className="watchlist-list">
            {watchlist.map((hotelId) => {
              const hotel = hotels.find((item) => item.id === hotelId);
              if (!hotel) return null;
              const insight = insights.find((item) => item.hotelId === hotelId);
              return (
                <button type="button" key={hotelId} onClick={() => setSelectedId(hotelId)}>
                  <span><b>{hotel.name}</b><small>{insight?.title || 'Theo dõi'}</small></span>
                  <ChevronRight size={14} />
                </button>
              );
            })}
          </div>
        ) : <EmptyData>Chưa theo dõi khách sạn nào.</EmptyData>}
      </Panel>
    </div>
  </>;
}

function HotelAnalysis({ notify, favoritesOnly = false, favoriteHotelIds = [], onToggleFavorite }) {
  const { hotels, cities, refresh } = useHotelData();
  const { role } = useAuth();
  const [searchParams] = useSearchParams();
  const searchFromUrl = searchParams.get('search') || '';
  const [city, setCity] = useState('Tất cả');
  const [star, setStar] = useState('Tất cả');
  const [query, setQuery] = useState(searchFromUrl);
  const [editingHotel, setEditingHotel] = useState(null);
  const [showHotelEditor, setShowHotelEditor] = useState(false);
  useEffect(() => setQuery(searchFromUrl), [searchFromUrl]);
  const visibleHotels = favoritesOnly
    ? hotels.filter((hotel) => favoriteHotelIds.includes(String(hotel.id)))
    : hotels;
  const searchedHotels = query.trim() ? searchHotels(visibleHotels, query) : visibleHotels;
  const filtered = searchedHotels.filter((hotel) =>
    (city === 'Tất cả' || hotel.city === city) &&
    (star === 'Tất cả' || `${hotel.stars} sao` === star));
  const removeHotel = async (hotel) => {
    if (!window.confirm(`Xóa ${hotel.name}? Các snapshot giá liên quan cũng sẽ bị xóa.`)) return;
    try {
      const { error: deleteError } = await supabase.from('hotels').delete().eq('id', hotel.id).select('id').single();
      if (deleteError) throw deleteError;
      refresh();
      notify('Đã xóa khách sạn và snapshot giá liên quan.');
    } catch (deleteError) {
      notify(deleteError.message || 'Không thể xóa khách sạn.', 'error');
    }
  };
  return <>
    <PageHeading
      eyebrow={favoritesOnly ? 'KHÔNG GIAN CÁ NHÂN' : 'DANH MỤC KHÁCH SẠN'}
      title={favoritesOnly ? 'Khách sạn yêu thích' : 'Phân tích khách sạn'}
      description={favoritesOnly
        ? 'Lưu lại những khách sạn bạn muốn theo dõi trên tài khoản này.'
        : showEstimateLabels
          ? 'Các trường ước tính được gắn nhãn riêng; không phải thông tin đã xác minh.'
          : 'Phân tích danh mục khách sạn và các trường dữ liệu đã nhập.'}
      action={<div className="heading-actions">
        <span className="result-count">{filtered.length} khách sạn</span>
        {favoritesOnly
          ? <Link className="button button-outline" to="/hotels"><Building2 size={14} />Khám phá khách sạn</Link>
          : role === 'admin' && <button className="button button-primary" onClick={() => { setEditingHotel(null); setShowHotelEditor(true); }}><Plus size={15} />Thêm khách sạn</button>}
      </div>}
    />
    <div className="filter-bar"><div className="filter-title"><Filter size={15} />Lọc danh mục</div><SelectFilter label="Thành phố" value={city} options={cities} onChange={setCity} /><SelectFilter label="Hạng sao" value={star} options={['2 sao', '3 sao', '4 sao', '5 sao']} onChange={setStar} /><label className="table-search"><Search size={14} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tên, thành phố, khu vực..." /></label></div>
    <div className="hotel-grid">{filtered.map((hotel) => {
      const cover = hotel.imageUrl
        ? `linear-gradient(180deg,transparent 35%,rgba(13,25,45,.62)),url("${hotel.imageUrl}")`
        : 'linear-gradient(135deg,#dce7f7,#a9bdd8)';
      return <article className="hotel-card" key={hotel.id}>
        <Link to={`/hotels/${hotel.id}`} className="hotel-card-link">
          <div className="hotel-cover" style={{ backgroundImage: cover }}><span className="hotel-city">{hotel.city}</span><span className="hotel-stars">{hotel.stars ? '★'.repeat(hotel.stars) : 'Chưa xếp hạng'}</span></div>
          <div className="hotel-card-body">
            <div className="hotel-title"><h3>{hotel.name}</h3>{hotel.rating !== null && hotel.rating !== undefined && <span><Star size={13} fill="currentColor" />{hotel.rating}</span>}</div>
            <p>{hotel.area ? `${hotel.area}, ` : ''}{hotel.city}</p>
            {showEstimateLabels && hotel.estimatedFields?.length > 0 && <span className="estimate-badge">ƯỚC TÍNH: {hotel.estimatedFields.map((field) => ESTIMATED_FIELD_LABELS[field] || field).join(', ')}</span>}
            <div className="hotel-data"><div><small>GIÁ TRUNG BÌNH TỪ SNAPSHOT</small><b>{hotel.base ? `${compactMoney(hotel.base)} ₫` : 'Chưa có dữ liệu'} <em>{hotel.base ? '/ snapshot' : ''}</em></b></div></div>
            <div className="room-chips">{hotel.roomTypes.slice(0, 3).map((type) => <span key={type}>{type}</span>)}</div>
          </div>
        </Link>
        {role !== 'admin' && <button
          type="button"
          className={`hotel-favorite-button ${favoriteHotelIds.includes(String(hotel.id)) ? 'active' : ''}`}
          onClick={() => onToggleFavorite?.(hotel.id)}
          aria-label={`${favoriteHotelIds.includes(String(hotel.id)) ? 'Bỏ khỏi' : 'Thêm vào'} khách sạn yêu thích: ${hotel.name}`}
          aria-pressed={favoriteHotelIds.includes(String(hotel.id))}
          title={favoriteHotelIds.includes(String(hotel.id)) ? 'Bỏ yêu thích' : 'Thêm vào yêu thích'}
        ><Heart size={16} fill={favoriteHotelIds.includes(String(hotel.id)) ? 'currentColor' : 'none'} /></button>}
        {role === 'admin' && <div className="hotel-admin-actions">
          <button className="button button-outline" onClick={() => { setEditingHotel(hotel); setShowHotelEditor(true); }}><Pencil size={13} />Sửa</button>
          <button className="button button-outline delete-action" onClick={() => removeHotel(hotel)}><Trash2 size={13} />Xóa</button>
        </div>}
      </article>;
    })}{filtered.length === 0 && <EmptyData>{favoritesOnly && favoriteHotelIds.length === 0
      ? 'Bạn chưa lưu khách sạn nào. Hãy khám phá danh mục và nhấn biểu tượng trái tim để thêm.'
      : 'Không tìm thấy khách sạn phù hợp.'}</EmptyData>}</div>
    {showHotelEditor && <HotelEditor hotel={editingHotel} onClose={() => setShowHotelEditor(false)} onSaved={refresh} notify={notify} />}
  </>;
}

function HotelEditor({ hotel, onClose, onSaved, notify }) {
  const [form, setForm] = useState(() => ({
    name: hotel?.name || '',
    city: hotel?.city || '',
    area: hotel?.area || '',
    stars: hotel?.stars ? String(hotel.stars) : '',
    rating: hotel?.rating === null || hotel?.rating === undefined ? '' : String(hotel.rating),
    ratingSourceUrl: hotel?.ratingSourceUrl || '',
    imageUrl: hotel?.imageUrl || '',
    roomTypes: hotel?.roomTypes?.join(', ') || '',
  }));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const payload = {
      name: form.name.trim(),
      city: form.city.trim(),
      area: form.area.trim() || null,
      stars: form.stars ? Number(form.stars) : null,
      rating: form.rating ? Number(form.rating) : null,
      rating_source_url: form.ratingSourceUrl.trim() || null,
      image_url: form.imageUrl.trim() || null,
      room_types: [...new Set(form.roomTypes.split(',').map((item) => item.trim()).filter(Boolean))],
    };

    try {
      const result = hotel
        ? await supabase.from('hotels').update(payload).eq('id', hotel.id).select('id').single()
        : await supabase.from('hotels').insert(payload).select('id').single();
      if (result.error) throw result.error;
      onSaved();
      notify(hotel ? 'Đã cập nhật khách sạn.' : 'Đã thêm khách sạn.');
      onClose();
    } catch (saveError) {
      setError(saveError.message || 'Không thể lưu khách sạn.');
    } finally {
      setBusy(false);
    }
  }

  return <div className="modal-backdrop" role="presentation">
    <form className="modal-card hotel-editor" onSubmit={handleSubmit} role="dialog" aria-modal="true" aria-labelledby="hotel-editor-title">
      <div className="modal-title"><div><small>QUẢN TRỊ DANH MỤC</small><h2 id="hotel-editor-title">{hotel ? 'Sửa khách sạn' : 'Thêm khách sạn'}</h2></div><button type="button" className="icon-button" aria-label="Đóng" onClick={onClose}>×</button></div>
      {error && <div className="auth-error" role="alert">{error}</div>}
      <label>Tên khách sạn<input required maxLength={200} value={form.name} onChange={update('name')} /></label>
      <div className="form-two">
        <label>Thành phố<input required maxLength={100} value={form.city} onChange={update('city')} /></label>
        <label>Khu vực<input maxLength={150} value={form.area} onChange={update('area')} /></label>
      </div>
      <div className="form-two">
        <label>Hạng sao<select value={form.stars} onChange={update('stars')}><option value="">Chưa có dữ liệu</option>{[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value} sao</option>)}</select></label>
        <label>Điểm đánh giá (0–5)<input type="number" min="0" max="5" step="0.1" value={form.rating} onChange={update('rating')} /></label>
      </div>
      <label>URL nguồn đánh giá<input type="url" value={form.ratingSourceUrl} onChange={update('ratingSourceUrl')} /></label>
      <label>URL hình ảnh<input type="url" value={form.imageUrl} onChange={update('imageUrl')} /></label>
      <label>Loại phòng (phân cách bằng dấu phẩy)<input value={form.roomTypes} onChange={update('roomTypes')} placeholder="Deluxe, Suite" /></label>
      <div className="modal-actions"><button type="button" className="button button-outline" onClick={onClose}>Hủy</button><button type="submit" className="button button-primary" disabled={busy}>{busy ? 'Đang lưu...' : 'Lưu'}</button></div>
    </form>
  </div>;
}

function HotelDetail() {
  const { hotels, priceRecords, performanceRecords } = useHotelData();
  const { hotelId } = useParams();
  const hotel = hotels.find((item) => item.id === Number(hotelId));
  const navigate = useNavigate();
  if (!hotel) return <div className="empty-state detail-empty">Không tìm thấy khách sạn. <button className="text-button" onClick={() => navigate('/hotels')}>Quay lại danh sách</button></div>;
  const hotelPrices = priceRecords.filter((record) => record.hotelId === hotel.id);
  const prices = [...new Set(hotelPrices.map((record) => record.date.slice(0, 7)))].sort().map((month) => ({
    month,
    price: averagePrice(hotelPrices.filter((record) => record.date.startsWith(month))),
  }));
  const benchmark = buildHotelBenchmarkComparison(hotel, hotels, performanceRecords);
  const kpi = benchmark?.kpi;
  const cover = hotel.imageUrl
    ? `linear-gradient(90deg,rgba(13,25,45,.76),rgba(13,25,45,.06)),url("${hotel.imageUrl}")`
    : 'linear-gradient(135deg,#15243c,#36679c)';
  const location = `${hotel.area ? `${hotel.area}, ` : ''}${hotel.city}`;
  return <>
    <button className="back-link" onClick={() => navigate('/hotels')}><ChevronLeft size={16} />Danh sách khách sạn</button>
    <PageHeading eyebrow={`${hotel.city.toUpperCase()} · ${hotel.stars ? `${hotel.stars} SAO` : 'CHƯA XẾP HẠNG'}`} title={hotel.name} description={`${location}${hotel.rating === null ? '' : ` · Đánh giá ${hotel.rating}/5`}`} />
    {showEstimateLabels && hotel.estimatedFields?.length > 0 && <div className="estimate-notice">Các trường sau là ước tính tham khảo, chưa được xác minh: {hotel.estimatedFields.map((field) => ESTIMATED_FIELD_LABELS[field] || field).join(', ')}.</div>}
    <div className="detail-hero" style={{ backgroundImage: cover }}><div><span>{hotel.stars ? `KHÁCH SẠN ${hotel.stars} SAO` : 'THÔNG TIN CƠ SỞ'}</span><h2>{hotel.name}</h2><p>{location}</p></div></div>
    <div className="metric-strip">
      <Metric label="Giá trung bình từ snapshot" value={hotel.base ? `${compactMoney(hotel.base)} ₫` : '—'} note={hotelPrices.length ? `${hotelPrices.length} bản ghi giá` : 'Chưa có snapshot giá'} />
      <Metric label="ADR vận hành" value={kpi ? `${money(kpi.adr)} ₫` : '—'} note={benchmark?.ari ? `ARI ${benchmark.ari} vs phân khúc` : 'Chưa có dữ liệu vận hành'} />
      <Metric label="Công suất phòng" value={kpi ? `${kpi.occupancy.toFixed(1)}%` : '—'} note={benchmark?.mpi ? `MPI ${benchmark.mpi} vs phân khúc` : 'Chưa có dữ liệu vận hành'} />
      <Metric label="RevPAR bình quân" value={kpi ? `${money(kpi.revpar)} ₫` : '—'} note={benchmark?.rgi ? `RGI ${benchmark.rgi} · ${benchmark.peerCount} đối chứng` : 'Chưa có dữ liệu vận hành'} />
    </div>
    <div className="dashboard-grid">
      <Panel title="Giá phòng đã ghi nhận" subtitle="Trung bình theo tháng ghi nhận · VNĐ" className="panel-large">
        {prices.length ? <div className="chart-area tall-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={prices}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={(value) => `${(value / 1000000).toFixed(0)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><Tooltip content={<ChartTooltip />} /><Line dataKey="price" name="Giá snapshot" stroke="#3268e9" strokeWidth={2.5} dot={false} /></LineChart></ResponsiveContainer></div> : <EmptyData />}
      </Panel>
      <Panel title="Loại phòng" subtitle="Chỉ hiển thị loại phòng có trong nguồn dữ liệu">
        {hotel.roomTypes.length ? <div className="room-list">{hotel.roomTypes.map((type, index) => <div key={type}><span className="room-number">{String(index + 1).padStart(2, '0')}</span><b>{type}</b></div>)}</div> : <EmptyData />}
      </Panel>
      <Panel title="Xu hướng ADR & RevPAR" subtitle={benchmark?.segmentAvg ? `Trung bình phân khúc: ADR ${money(benchmark.segmentAvg.adr)} ₫ · RevPAR ${money(benchmark.segmentAvg.revpar)} ₫` : 'Hiệu quả vận hành theo tháng'}>
        {benchmark?.monthly.length ? <div className="chart-area medium-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={benchmark.monthly}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={(value) => `${(value / 1000000).toFixed(0)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={38} /><Tooltip content={<ChartTooltip />} /><Legend /><Line dataKey="adr" name="ADR" stroke="#3268e9" strokeWidth={2.5} dot={false} /><Line dataKey="revpar" name="RevPAR" stroke="#27a77a" strokeWidth={2.5} dot={false} /></LineChart></ResponsiveContainer></div> : <EmptyData>Chưa có dữ liệu vận hành cho khách sạn này.</EmptyData>}
      </Panel>
      <Panel title="Công suất phòng theo tháng" subtitle={benchmark?.segmentAvg ? `Trung bình phân khúc: ${benchmark.segmentAvg.occupancy}%` : 'Tỷ lệ lấp đầy (%)'}>
        {benchmark?.monthly.length ? <div className="chart-area medium-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={benchmark.monthly}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis domain={[0, 100]} tickFormatter={(value) => `${value}%`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={38} /><Tooltip formatter={(value) => [`${Number(value).toFixed(1)}%`, 'Công suất']} /><Bar dataKey="occupancy" name="Công suất phòng" fill="#7298f5" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div> : <EmptyData>Chưa có dữ liệu công suất phòng.</EmptyData>}
      </Panel>
    </div>
  </>;
}

function CompetitorAnalysis({ notify }) {
  const { hotels, priceRecords, performanceRecords } = useHotelData();
  const [selectedIds, setSelectedIds] = useState(null);
  const selected = selectedIds || hotels.slice(0, 3).map((hotel) => hotel.id);
  const candidates = selected.map((id) => hotels.find((hotel) => hotel.id === id)).filter(Boolean);
  const toggle = (id) => setSelectedIds((current) => {
    const value = current || selected;
    return value.includes(id) ? value.filter((item) => item !== id) : value.length < 5 ? [...value, id] : value;
  });
  const monthsWithPrices = [...new Set(priceRecords
    .filter((record) => candidates.some((hotel) => hotel.id === record.hotelId))
    .map((record) => record.date.slice(0, 7)))].sort();
  const comparisonData = monthsWithPrices.map((month) => {
    const row = { month };
    candidates.forEach((hotel) => {
      const observations = priceRecords.filter((record) => record.hotelId === hotel.id && record.date.startsWith(month));
      row[hotel.name] = observations.length
        ? observations.reduce((sum, record) => sum + record.price, 0) / observations.length / 1000000
        : null;
    });
    return row;
  });
  const benchmark = useMemo(
    () => buildCompetitorBenchmark(candidates, priceRecords, performanceRecords),
    [candidates, priceRecords, performanceRecords],
  );
  const exportComparison = () => {
    const rows = benchmark.rows
      .filter((row) => row.avgPrice !== null || row.revpar !== null)
      .map((row) => ({
        hotel: row.hotel,
        city: row.city,
        stars: row.stars || '',
        avgPrice: row.avgPrice ?? '',
        minPrice: row.minPrice ?? '',
        maxPrice: row.maxPrice ?? '',
        adr: row.adr ?? '',
        occupancy: row.occupancy ?? '',
        revpar: row.revpar ?? '',
        mpi: row.mpi ?? '',
        ari: row.ari ?? '',
        rgi: row.rgi ?? '',
      }));
    if (!rows.length) {
      notify('Chưa có dữ liệu giá hoặc vận hành để xuất.', 'error');
      return;
    }
    exportCsv(rows, 'hotel-bi-so-sanh.csv');
    notify('Đã xuất dữ liệu so sánh');
  };
  return <>
    <PageHeading eyebrow="BENCHMARK THỊ TRƯỜNG" title="So sánh cạnh tranh" description="So sánh giá snapshot, KPI vận hành và chỉ số cạnh tranh (MPI, ARI, RGI) giữa tối đa 5 khách sạn." />
    <Panel title="Chọn khách sạn để so sánh" subtitle={`Đã chọn ${selected.length}/5 khách sạn`}><div className="competitor-select">{hotels.map((hotel) => <button key={hotel.id} className={`competitor-chip ${selected.includes(hotel.id) ? 'selected' : ''}`} onClick={() => toggle(hotel.id)}><span className="competitor-check">{selected.includes(hotel.id) ? '✓' : '+'}</span>{hotel.name}</button>)}{hotels.length === 0 && <EmptyData />}</div>{hotels.length > 0 && selected.length < 2 && <div className="inline-warning">Chọn ít nhất 2 khách sạn để bắt đầu so sánh.</div>}</Panel>
    {selected.length >= 2 && <>
      <div className="dashboard-grid comparison-grid"><Panel title="So sánh giá phòng" subtitle="Triệu VNĐ / snapshot theo tháng ghi nhận" className="panel-large">{comparisonData.length ? <div className="chart-area tall-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={comparisonData}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><Tooltip formatter={(value) => [`${Number(value).toFixed(2)} triệu ₫`, '']} /><Legend />{candidates.map((hotel, index) => <Line key={hotel.id} dataKey={hotel.name} connectNulls={false} stroke={['#3268e9', '#44b899', '#efaa54', '#956be4', '#ec7187'][index]} strokeWidth={2} dot={false} />)}</LineChart></ResponsiveContainer></div> : <EmptyData />}</Panel></div>
      <Panel title="Bảng so sánh giá snapshot" subtitle="Tổng hợp từ snapshot giá đã ghi nhận"><div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>KHU VỰC</th><th>HẠNG SAO</th><th>GIÁ TB</th><th>GIÁ THẤP NHẤT</th><th>GIÁ CAO NHẤT</th></tr></thead><tbody>{benchmark.rows.map((row) => <tr key={row.hotelId}><td><b>{row.hotel}</b></td><td>{row.city}</td><td>{row.stars ? <span className="stars">{'★'.repeat(row.stars)}</span> : '—'}</td><td>{row.avgPrice !== null ? `${money(row.avgPrice)} ₫` : '—'}</td><td>{row.minPrice !== null ? `${money(row.minPrice)} ₫` : '—'}</td><td>{row.maxPrice !== null ? `${money(row.maxPrice)} ₫` : '—'}</td></tr>)}</tbody></table></div></Panel>
      <Panel title="So sánh KPI & Chỉ số cạnh tranh (CompSet)" subtitle={benchmark.compset.hotelCount ? `Trung bình nhóm đối thủ: ADR ${money(benchmark.compset.adr)} ₫ · Công suất ${benchmark.compset.occupancy}% · RevPAR ${money(benchmark.compset.revpar)} ₫` : 'Cần dữ liệu vận hành để tính chỉ số cạnh tranh'}>
        {benchmark.compset.hotelCount > 0 ? <>
          <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>ADR</th><th>CÔNG SUẤT</th><th>REVPAR</th><th>MPI</th><th>ARI</th><th>RGI</th></tr></thead><tbody>{benchmark.rows.map((row) => <tr key={row.hotelId}><td><b>{row.hotel}</b></td><td>{row.adr !== null ? `${money(row.adr)} ₫` : '—'}</td><td>{row.occupancy !== null ? `${row.occupancy.toFixed(1)}%` : '—'}</td><td>{row.revpar !== null ? `${money(row.revpar)} ₫` : '—'}</td><td>{row.mpi !== null ? row.mpi : '—'}</td><td>{row.ari !== null ? row.ari : '—'}</td><td><b>{row.rgi !== null ? row.rgi : '—'}</b></td></tr>)}</tbody></table></div>
          <div className="radar-note">MPI = Công suất / Công suất nhóm · ARI = ADR / ADR nhóm · RGI = RevPAR / RevPAR nhóm (Trên 100 là vượt trung bình nhóm đối thủ).</div>
        </> : <EmptyData>Chưa có dữ liệu vận hành cho các khách sạn đang chọn.</EmptyData>}
      </Panel>
    </>}
    <div className="page-actions"><button className="button button-primary" onClick={exportComparison} disabled={!benchmark.rows.some((row) => row.avgPrice !== null || row.revpar !== null)}><Download size={15} />Xuất bảng so sánh</button></div>
  </>;
}

function Reports({ notify }) {
  const { hotels, priceRecords, performanceRecords } = useHotelData();
  const [report, setReport] = useState('Giá phòng');
  const [hotel, setHotel] = useState('Tất cả');
  const [period, setPeriod] = useState('12 tháng qua');
  const [showAllRows, setShowAllRows] = useState(false);
  const cutoff = new Date();
  cutoff.setMonth(cutoff.getMonth() - (period === '3 tháng qua' ? 3 : period === '6 tháng qua' ? 6 : 12));
  const data = useMemo(() => {
    if (report === 'Giá phòng') {
      return priceRecords.filter((item) => (hotel === 'Tất cả' || item.hotel === hotel) && new Date(item.date) >= cutoff);
    }
    if (report === 'Hiệu quả kinh doanh (KPI)') {
      const scoped = filterPerformanceRecords(performanceRecords, hotels, { period, reportYear: DASHBOARD_YEAR })
        .filter((item) => hotel === 'Tất cả' || item.hotel === hotel);
      return calculateHotelKpis(scoped);
    }
    return hotels.filter((item) => hotel === 'Tất cả' || item.name === hotel);
  }, [report, hotel, period, priceRecords, performanceRecords, hotels]);
  const anomalies = useMemo(() => detectPriceAnomalies(priceRecords), [priceRecords]);
  const executiveSummary = useMemo(
    () => buildExecutiveSummary({ hotels, priceRecords, performanceRecords, anomalies }),
    [hotels, priceRecords, performanceRecords, anomalies],
  );
  const handleExport = () => {
    if (!data.length) {
      notify('Không có dữ liệu để xuất.', 'error');
      return;
    }
    exportCsv(data, `hotel-bi-${report.toLowerCase().replaceAll(' ', '-')}.csv`);
    notify('Báo cáo CSV đã được tải xuống');
  };
  return <>
    <PageHeading eyebrow="TRUNG TÂM BÁO CÁO" title="Báo cáo thống kê" description="Tùy chỉnh, xem trước và xuất báo cáo theo nhu cầu phân tích." />
    <Panel title="Thiết lập báo cáo" subtitle="Chọn báo cáo từ dữ liệu thực đã có"><div className="report-filters"><SelectFilter label="Loại báo cáo" value={report} options={['Giá phòng', 'Hiệu quả kinh doanh (KPI)', 'Danh mục khách sạn']} onChange={(value) => { setReport(value); setShowAllRows(false); }} /><SelectFilter label="Khách sạn" value={hotel} options={hotels.map((item) => item.name)} onChange={setHotel} /><SelectFilter label="Khoảng thời gian" value={period} options={['12 tháng qua', '6 tháng qua', '3 tháng qua']} onChange={setPeriod} /><button className="button button-primary" onClick={() => notify(data.length ? `Đã tạo báo cáo ${report}` : 'Không có dữ liệu trong phạm vi đã chọn.', data.length ? 'success' : 'error')}><FileBarChart2 size={15} />Tạo báo cáo</button></div></Panel>
    <div className="report-summary"><div className="report-summary-icon"><FileBarChart2 size={21} /></div><div><b>{report}</b><span>{data.length} bản ghi · Kỳ: {period}</span></div><div className="report-buttons"><button className="button button-outline" onClick={handleExport} disabled={!data.length}><Download size={15} />Xuất CSV</button><button className="button button-outline" onClick={() => { setShowAllRows(true); window.setTimeout(() => window.print(), 100); }}><Download size={15} />Xuất PDF</button></div></div>
    {executiveSummary.length > 0 && (
      <Panel title="Nhận định điều hành (Executive Summary)" subtitle="Tự động đính kèm trong bản in PDF">
        <div className="executive-grid">
          {executiveSummary.map((item) => (
            <div key={item.id} className={`executive-card tone-${item.tone}`}>
              <span>{item.label}</span>
              <p>{item.text}</p>
            </div>
          ))}
        </div>
      </Panel>
    )}
    <Panel
      title="Xem trước báo cáo"
      subtitle={`Tổng hợp ${data.length} bản ghi`}
      action={report === 'Giá phòng' && data.length > 12 ? (
        <button type="button" className="button button-outline" onClick={() => setShowAllRows((prev) => !prev)}>
          {showAllRows ? 'Thu gọn (12 dòng)' : `Xem toàn bộ (${data.length} dòng)`}
        </button>
      ) : null}
    >
      <ReportPreview report={report} data={data} showAll={showAllRows} />
    </Panel>
    <div className="report-note">Lưu ý: Xuất PDF sử dụng hộp thoại in của trình duyệt (đã tự động mở toàn bộ dữ liệu và đính kèm nhận định điều hành). Chọn “Save as PDF” để lưu báo cáo.</div>
  </>;
}
function ReportPreview({ report, data, showAll = false }) {
  if (!data.length) return <EmptyData />;
  const visibleRows = showAll ? data : data.slice(0, 12);
  if (report === 'Giá phòng') return <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>THÀNH PHỐ</th><th>HẠNG</th><th>LOẠI PHÒNG</th><th>GIÁ SNAPSHOT</th><th>NGÀY LƯU TRÚ</th><th>NGÀY GHI NHẬN</th><th>NGUỒN</th></tr></thead><tbody>{visibleRows.map((row) => <tr key={row.id}><td><b>{row.hotel}</b></td><td>{row.city}</td><td>{row.stars ? `${row.stars} sao` : '—'}</td><td>{row.roomType}</td><td>{money(row.price)} ₫</td><td>{row.stayDate || '—'}</td><td>{row.date}</td><td>{displaySource(row.source)}</td></tr>)}</tbody></table></div>;
  if (report === 'Hiệu quả kinh doanh (KPI)') return <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>THÀNH PHỐ</th><th>SỐ THÁNG</th><th>PHÒNG ĐÃ BÁN</th><th>ADR</th><th>CÔNG SUẤT</th><th>REVPAR</th><th>DOANH THU</th><th>XẾP LOẠI</th></tr></thead><tbody>{data.map((row) => <tr key={row.hotelId}><td><b>{row.hotel}</b></td><td>{row.city}</td><td>{row.monthsTracked}</td><td>{money(row.roomsSold)}</td><td>{money(row.adr)} ₫</td><td>{row.occupancy.toFixed(1)}%</td><td>{money(row.revpar)} ₫</td><td>{compactRevenue(row.revenue)}</td><td>{row.tier}</td></tr>)}</tbody></table></div>;
  return <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>THÀNH PHỐ</th><th>KHU VỰC</th><th>HẠNG SAO</th><th>LOẠI PHÒNG ĐÃ GHI NHẬN</th></tr></thead><tbody>{data.map((row) => <tr key={row.id}><td><b>{row.name}</b></td><td>{row.city}</td><td>{row.area || '—'}</td><td>{row.stars ? `${row.stars} sao` : '—'}</td><td>{row.roomTypes.join(', ') || '—'}</td></tr>)}</tbody></table></div>;
}

function DataManagement({ notify }) {
  const { hotels, priceRecords, performanceRecords, source, refresh } = useHotelData();
  const { role } = useAuth();
  const [activeTab, setActiveTab] = useState('prices');
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [editingPrice, setEditingPrice] = useState(null);
  const [showPriceEditor, setShowPriceEditor] = useState(false);
  const [showPriceImport, setShowPriceImport] = useState(false);
  const [editingPerformance, setEditingPerformance] = useState(null);
  const [showPerformanceEditor, setShowPerformanceEditor] = useState(false);
  const [showPerformanceImport, setShowPerformanceImport] = useState(false);
  const filtered = priceRecords.filter((row) =>
    row.hotel.toLowerCase().includes(query.toLowerCase()) ||
    row.city.toLowerCase().includes(query.toLowerCase()) ||
    row.roomType.toLowerCase().includes(query.toLowerCase()));
  const pageRows = filtered.slice((page - 1) * 10, page * 10);
  const duplicates = priceRecords.length - new Set(priceRecords.map((row) => `${row.hotelId}|${row.roomType}|${row.date}`)).size;
  const incomplete = priceRecords.filter((row) => !row.hotel || !row.roomType || !row.price || !row.date || !row.source).length;
  const exportData = () => {
    if (!filtered.length) {
      notify('Không có dữ liệu để xuất.', 'error');
      return;
    }
    exportCsv(filtered, 'hotel-bi-du-lieu-gia-phong.csv');
  };
  const removePrice = async (row) => {
    if (!window.confirm(`Xóa snapshot giá của ${row.hotel} (${row.date})?`)) return;
    try {
      const { error: deleteError } = await supabase.from('room_price_snapshots').delete().eq('id', row.id).select('id').single();
      if (deleteError) throw deleteError;
      refresh();
      notify('Đã xóa snapshot giá.');
    } catch (deleteError) {
      notify(deleteError.message || 'Không thể xóa snapshot giá.', 'error');
    }
  };
  const headingAction = activeTab === 'prices'
    ? (
      <div className="heading-actions">
        {role === 'admin' && <button className="button button-primary" onClick={() => { setEditingPrice(null); setShowPriceEditor(true); }} disabled={!hotels.length}><Plus size={15} />Thêm giá phòng</button>}
        {role === 'admin' && <button className="button button-outline" onClick={() => setShowPriceImport(true)} disabled={!hotels.length}><Upload size={15} />Nhập từ file</button>}
        <button className="button button-outline" onClick={refresh} disabled={source !== 'supabase'}>Làm mới dữ liệu</button>
      </div>
    )
    : (
      <div className="heading-actions">
        {role === 'admin' && <button className="button button-primary" onClick={() => { setEditingPerformance(null); setShowPerformanceEditor(true); }} disabled={!hotels.length}><Plus size={15} />Thêm kỳ vận hành</button>}
        {role === 'admin' && <button className="button button-outline" onClick={() => setShowPerformanceImport(true)} disabled={!hotels.length}><Upload size={15} />Nhập từ file</button>}
        <button className="button button-outline" onClick={refresh} disabled={source !== 'supabase'}>Làm mới dữ liệu</button>
      </div>
    );
  return <>
    <PageHeading
      eyebrow="QUẢN TRỊ DỮ LIỆU"
      title="Quản lý dữ liệu"
      description={activeTab === 'prices'
        ? 'Tra cứu và quản lý dữ liệu giá phòng đã ghi nhận.'
        : 'Kiểm tra chất lượng, thêm/sửa và nhập hàng loạt hiệu quả vận hành tháng (hotel_monthly_performance).'}
      action={headingAction}
    />
    <div style={{ marginBottom: 16 }}>
      <div className="segmented-toggle" role="tablist" aria-label="Bảng dữ liệu quản trị">
        <button type="button" role="tab" aria-selected={activeTab === 'prices'} className={activeTab === 'prices' ? 'active' : ''} onClick={() => setActiveTab('prices')}>
          Giá phòng quan sát ({money(priceRecords.length)})
        </button>
        <button type="button" role="tab" aria-selected={activeTab === 'performance'} className={activeTab === 'performance' ? 'active' : ''} onClick={() => setActiveTab('performance')}>
          Hiệu quả vận hành tháng ({money(performanceRecords.length)})
        </button>
      </div>
    </div>
    {activeTab === 'prices' ? <>
      <div className="data-stats"><Metric label="Bản ghi giá" value={money(priceRecords.length)} note="Bản ghi đã lưu" /><Metric label="Khách sạn" value={money(hotels.length)} note="Danh mục hệ thống" /><Metric label="Bản ghi trùng lặp" value={money(duplicates)} note="Theo khách sạn, loại phòng, ngày" /><Metric label="Thiếu trường bắt buộc" value={money(incomplete)} note="Trong các snapshot hiện có" /></div>
      <Panel title="Kho dữ liệu giá phòng" subtitle={`${filtered.length} bản ghi phù hợp`} action={<div className="data-actions"><label className="table-search"><Search size={14} /><input value={query} onChange={(event) => { setQuery(event.target.value); setPage(1); }} placeholder="Tìm kiếm dữ liệu..." /></label><button className="button button-outline" onClick={exportData} disabled={!filtered.length}><Download size={15} />Export CSV</button></div>}>
        {source !== 'unconfigured' && <div className="read-only-note">{role === 'admin' ? 'Bạn đang quản lý dữ liệu với quyền admin.' : 'Tài khoản user chỉ xem; chỉ admin được thêm, sửa hoặc xóa dữ liệu.'}</div>}
        <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>THÀNH PHỐ</th><th>HẠNG</th><th>LOẠI PHÒNG</th><th>GIÁ SNAPSHOT</th><th>NGÀY LƯU TRÚ</th><th>NGÀY GHI NHẬN</th><th>NGUỒN</th>{role === 'admin' && <th>THAO TÁC</th>}</tr></thead><tbody>{pageRows.map((row) => <tr key={row.id}><td><b>{row.hotel}</b></td><td>{row.city}</td><td>{row.stars ? `${row.stars} sao` : '—'}</td><td>{row.roomType}</td><td className="money-cell">{money(row.price)} ₫</td><td>{row.stayDate || '—'}</td><td>{row.date}</td><td><span className="source-tag">{displaySource(row.source)}</span></td>{role === 'admin' && <td><div className="row-actions"><button aria-label={`Sửa giá ${row.hotel}`} onClick={() => { setEditingPrice(row); setShowPriceEditor(true); }}><Pencil size={13} /></button><button className="delete-action" aria-label={`Xóa giá ${row.hotel}`} onClick={() => removePrice(row)}><Trash2 size={13} /></button></div></td>}</tr>)}</tbody></table>{pageRows.length === 0 && <EmptyData>Không có snapshot giá phù hợp.</EmptyData>}</div>
        <Pagination page={page} total={filtered.length} onChange={setPage} />
      </Panel>
      {showPriceEditor && <PriceEditor price={editingPrice} hotels={hotels} onClose={() => setShowPriceEditor(false)} onSaved={refresh} notify={notify} />}
      {showPriceImport && <PriceImportDialog hotels={hotels} existing={priceRecords} onClose={() => setShowPriceImport(false)} onImported={refresh} notify={notify} />}
    </> : (
      <PerformanceDataPanel
        notify={notify}
        showEditor={showPerformanceEditor}
        editingRecord={editingPerformance}
        onEdit={(row) => { setEditingPerformance(row); setShowPerformanceEditor(true); }}
        onCloseEditor={() => setShowPerformanceEditor(false)}
        showImport={showPerformanceImport}
        onCloseImport={() => setShowPerformanceImport(false)}
      />
    )}
  </>;
}

function PriceEditor({ price, hotels, onClose, onSaved, notify }) {
  const [form, setForm] = useState(() => ({
    hotelId: String(price?.hotelId || hotels[0]?.id || ''),
    roomType: price?.roomType || '',
    price: price?.price ? String(price.price) : '',
    currency: price?.currency || 'VND',
    stayDate: price?.stayDate || '',
    source: price?.source || '',
    sourceUrl: price?.sourceUrl || '',
  }));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const payload = {
      hotel_id: Number(form.hotelId),
      room_type: form.roomType.trim(),
      price: Number(form.price),
      currency: form.currency.trim().toUpperCase(),
      stay_date: form.stayDate || null,
      source_name: form.source.trim(),
      source_url: form.sourceUrl.trim() || null,
    };

    try {
      const result = price
        ? await supabase.from('room_price_snapshots').update(payload).eq('id', price.id).select('id').single()
        : await supabase.from('room_price_snapshots').insert(payload).select('id').single();
      if (result.error) throw result.error;
      onSaved();
      notify(price ? 'Đã cập nhật snapshot giá.' : 'Đã thêm snapshot giá.');
      onClose();
    } catch (saveError) {
      setError(saveError.message || 'Không thể lưu snapshot giá.');
    } finally {
      setBusy(false);
    }
  }

  return <div className="modal-backdrop" role="presentation">
    <form className="modal-card" onSubmit={handleSubmit} role="dialog" aria-modal="true" aria-labelledby="price-editor-title">
      <div className="modal-title"><div><small>QUẢN TRỊ DỮ LIỆU</small><h2 id="price-editor-title">{price ? 'Sửa snapshot giá' : 'Thêm snapshot giá'}</h2></div><button type="button" className="icon-button" aria-label="Đóng" onClick={onClose}>×</button></div>
      {error && <div className="auth-error" role="alert">{error}</div>}
      <label>Khách sạn<select required value={form.hotelId} onChange={update('hotelId')}>{hotels.map((hotel) => <option key={hotel.id} value={hotel.id}>{hotel.name} — {hotel.city}</option>)}</select></label>
      <div className="form-two">
        <label>Loại phòng<input required maxLength={120} value={form.roomType} onChange={update('roomType')} /></label>
        <label>Giá/đêm<input required type="number" min="0.01" step="0.01" value={form.price} onChange={update('price')} /></label>
      </div>
      <div className="form-two">
        <label>Tiền tệ<input required maxLength={3} minLength={3} value={form.currency} onChange={update('currency')} /></label>
        <label>Ngày lưu trú (nếu có)<input type="date" value={form.stayDate} onChange={update('stayDate')} /></label>
      </div>
      <label>Nguồn giá<input required maxLength={200} value={displaySource(form.source)} onChange={update('source')} /></label>
      <label>URL nguồn<input type="url" value={form.sourceUrl} onChange={update('sourceUrl')} /></label>
      <div className="modal-actions"><button type="button" className="button button-outline" onClick={onClose}>Hủy</button><button type="submit" className="button button-primary" disabled={busy || !hotels.length}>{busy ? 'Đang lưu...' : 'Lưu'}</button></div>
    </form>
  </div>;
}

function UserManagement({ notify }) {
  const { user, refreshRole } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function loadUsers() {
    setLoading(true);
    setError('');
    try {
      const { data, error: loadError } = await supabase.rpc('admin_list_users');
      if (loadError) throw loadError;
      setUsers(data || []);
    } catch (loadError) {
      setError(loadError.message || 'Không thể tải danh sách tài khoản.');
    } finally {
      setLoading(false);
    }
  }

  React.useEffect(() => { loadUsers(); }, []);

  async function changeRole(account, requestedRole) {
    try {
      const { error: updateError } = await supabase.rpc('admin_set_user_role', {
        target_user_id: account.user_id,
        requested_role: requestedRole,
      });
      if (updateError) throw updateError;
      notify(`Đã đổi quyền ${account.email} thành ${requestedRole}.`);
      if (account.user_id === user?.id) await refreshRole();
      await loadUsers();
    } catch (updateError) {
      notify(updateError.message || 'Không thể thay đổi quyền.', 'error');
    }
  }

  return <>
    <PageHeading eyebrow="QUẢN TRỊ HỆ THỐNG" title="Quản lý người dùng" description="Chỉ admin được xem tài khoản và thay đổi role." action={<button className="button button-outline" onClick={loadUsers}>Làm mới</button>} />
    {error && <div className="auth-error" role="alert">{error}</div>}
    <Panel title="Tài khoản" subtitle={`${users.length} tài khoản`}>
      {loading ? <div className="empty-state">Đang tải tài khoản...</div> : <div className="table-wrap"><table><thead><tr><th>EMAIL</th><th>ROLE</th><th>NGÀY TẠO</th><th>THAY ĐỔI QUYỀN</th></tr></thead><tbody>{users.map((account) => <tr key={account.user_id}><td><b>{account.email || 'Email chưa xác nhận'}</b></td><td>{account.user_role === 'admin' ? 'Quản trị viên' : 'Người dùng'}</td><td>{new Date(account.created_at).toLocaleDateString('vi-VN')}</td><td><select value={account.user_role} onChange={(event) => changeRole(account, event.target.value)} aria-label={`Quyền của ${account.email}`}><option value="user">Người dùng</option><option value="admin">Quản trị viên</option></select></td></tr>)}</tbody></table>{users.length === 0 && <EmptyData>Chưa có tài khoản.</EmptyData>}</div>}
    </Panel>
  </>;
}

function AccessDenied() {
  return <div className="panel access-denied"><Shield size={22} /><h2>Chỉ quản trị viên được truy cập</h2><p>Quyền truy cập được xác thực từ hệ thống.</p><Link className="button button-outline" to="/">Quay lại dashboard</Link></div>;
}

function ProfilePage({ notify }) {
  const { user, role } = useAuth();
  const [password, setPassword] = useState('');
  const [passwordConfirmation, setPasswordConfirmation] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const formatDate = (value) => {
    if (!value) return 'Chưa có thông tin';
    const date = new Date(value);
    return Number.isFinite(date.getTime()) ? date.toLocaleString('vi-VN') : 'Chưa có thông tin';
  };

  async function handlePasswordUpdate(event) {
    event.preventDefault();
    setError('');
    if (password.length < 8) {
      setError('Mật khẩu mới cần có ít nhất 8 ký tự.');
      return;
    }
    if (password !== passwordConfirmation) {
      setError('Mật khẩu xác nhận chưa khớp.');
      return;
    }
    if (!supabase) {
      setError('Hệ thống xác thực chưa sẵn sàng.');
      return;
    }

    setBusy(true);
    try {
      const { error: updateError } = await supabase.auth.updateUser({ password });
      if (updateError) throw updateError;
      setPassword('');
      setPasswordConfirmation('');
      notify('Mật khẩu đã được cập nhật.');
    } catch (updateError) {
      setError(updateError.message || 'Không thể cập nhật mật khẩu.');
    } finally {
      setBusy(false);
    }
  }

  return <>
    <PageHeading eyebrow="TÀI KHOẢN" title="Hồ sơ cá nhân" description="Xem thông tin tài khoản và cập nhật mật khẩu đăng nhập." />
    <div className="profile-grid">
      <Panel title="Thông tin tài khoản" subtitle="Thông tin xác thực từ phiên đăng nhập">
        <div className="profile-details">
          <div><span>Email</span><b>{user?.email || 'Chưa xác nhận'}</b></div>
          <div><span>Vai trò</span><b>{role === 'admin' ? 'Quản trị viên' : 'Người dùng'}</b></div>
          <div><span>Ngày tạo tài khoản</span><b>{formatDate(user?.created_at)}</b></div>
          <div><span>Đăng nhập gần nhất</span><b>{formatDate(user?.last_sign_in_at)}</b></div>
        </div>
      </Panel>
      <Panel title="Đổi mật khẩu" subtitle="Mật khẩu mới cần có ít nhất 8 ký tự">
        <form className="profile-password-form" onSubmit={handlePasswordUpdate}>
          {error && <div className="auth-error" role="alert">{error}</div>}
          <label>Mật khẩu mới<input type="password" autoComplete="new-password" minLength={8} required value={password} onChange={(event) => setPassword(event.target.value)} /></label>
          <label>Xác nhận mật khẩu mới<input type="password" autoComplete="new-password" minLength={8} required value={passwordConfirmation} onChange={(event) => setPasswordConfirmation(event.target.value)} /></label>
          <button type="submit" className="button button-primary" disabled={busy}>{busy ? 'Đang cập nhật...' : 'Cập nhật mật khẩu'}</button>
        </form>
      </Panel>
    </div>
  </>;
}

function SettingsPage({ notify, theme, onToggleTheme }) {
  const { source } = useHotelData();
  const [compact, setCompact] = useState(false);
  const [notifications, setNotifications] = useState(true);
  return <>
    <PageHeading eyebrow="TÙY CHỈNH HỆ THỐNG" title="Cài đặt" description="Quản lý tùy chọn giao diện và trải nghiệm Hotel BI." />
    <Panel title="Tùy chọn giao diện" subtitle="Các thiết lập được áp dụng trong phiên hiện tại"><div className="settings-list"><div><span><b>Chế độ tối (Dark Mode)</b><small>Giảm độ chói khi sử dụng trong môi trường thiếu sáng</small></span><button type="button" className={`toggle ${theme === 'dark' ? 'on' : ''}`} onClick={onToggleTheme} aria-label="Bật chế độ tối"><i /></button></div><div><span><b>Giao diện thu gọn</b><small>Hiển thị thêm nội dung trên màn hình</small></span><button className={`toggle ${compact ? 'on' : ''}`} onClick={() => setCompact(!compact)} aria-label="Bật giao diện thu gọn"><i /></button></div><div><span><b>Thông báo trong ứng dụng</b><small>Nhận thông tin khi thao tác hoàn tất</small></span><button className={`toggle ${notifications ? 'on' : ''}`} onClick={() => setNotifications(!notifications)} aria-label="Bật thông báo"><i /></button></div><div><span><b>Đơn vị tiền tệ</b><small>Đơn vị hiển thị giá phòng và doanh thu</small></span><span className="setting-value">Việt Nam đồng (₫)</span></div></div><div className="settings-save"><button className="button button-primary" onClick={() => notify('Đã lưu tùy chọn trong phiên hiện tại')}>Lưu tùy chọn</button></div></Panel>
  </>;
}

function Pagination({ page, total, onChange }) {
  const pages = Math.max(1, Math.ceil(total / 10));
  return <div className="pagination"><span>Hiển thị <b>{total ? (page - 1) * 10 + 1 : 0}–{Math.min(page * 10, total)}</b> trên <b>{total}</b> bản ghi</span><div><button disabled={page <= 1} onClick={() => onChange(Math.max(1, page - 1))} aria-label="Trang trước"><ChevronLeft size={16} /></button><span>Trang {page} / {pages}</span><button disabled={page >= pages} onClick={() => onChange(Math.min(pages, page + 1))} aria-label="Trang sau"><ChevronRight size={16} /></button></div></div>;
}
function exportCsv(rows, filename) {
  if (!rows.length) return;
  const keys = Object.keys(rows[0]);
  const csv = [keys.join(','), ...rows.map((row) => keys.map((key) => `"${String(row[key] ?? '').replaceAll('"', '""')}"`).join(','))].join('\r\n');
  const blob = new Blob(['\ufeff', csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url; anchor.download = filename; anchor.click();
  URL.revokeObjectURL(url);
}

export default App;
