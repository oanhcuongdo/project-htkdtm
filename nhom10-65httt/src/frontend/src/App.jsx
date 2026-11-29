import React, { useMemo, useState } from 'react';
import { Link, NavLink, Route, Routes, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  Activity, ArrowUpRight, Bell, Building2, CalendarDays, ChevronDown, ChevronLeft, ChevronRight,
  ChevronsLeft, CircleHelp, Download, FileBarChart2, Filter, LayoutDashboard, Menu, Plus,
  Search, Settings, SlidersHorizontal, Sparkles, Star, TableProperties, Target, TrendingUp, Upload, Users, X,
} from 'lucide-react';
import {
  Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts';
import { businessMetrics, cities, hotels, monthlyMetrics, months, priceRecords, roomTypes } from './data';

const money = (value) => new Intl.NumberFormat('vi-VN').format(value || 0);
const compactMoney = (value) => `${(value / 1000000).toFixed(1)} tr`;
const revenueLabel = (value) => `${value.toFixed(1)} tỷ`;
const NAV = [
  { label: 'Tổng quan', path: '/', icon: LayoutDashboard },
  { label: 'Phân tích giá phòng', path: '/prices', icon: TrendingUp },
  { label: 'Phân tích doanh thu', path: '/revenue', icon: FileBarChart2 },
  { label: 'Hiệu quả kinh doanh', path: '/performance', icon: Target },
  { label: 'Phân tích khách sạn', path: '/hotels', icon: Building2 },
  { label: 'So sánh cạnh tranh', path: '/competitors', icon: Activity },
  { label: 'Báo cáo thống kê', path: '/reports', icon: TableProperties },
  { label: 'Quản lý dữ liệu', path: '/data', icon: SlidersHorizontal },
];

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [period, setPeriod] = useState('12 tháng qua');
  const [toast, setToast] = useState(null);
  const location = useLocation();
  const currentTitle = NAV.find((item) => item.path === location.pathname)?.label || 'Chi tiết khách sạn';
  const notify = (message, type = 'success') => { setToast({ message, type }); window.setTimeout(() => setToast(null), 2800); };
  return (
    <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
      <aside className={`sidebar ${sidebarOpen ? 'mobile-open' : ''}`}>
        <Link className="brand" to="/" aria-label="Hotel BI trang chủ">
          <span className="brand-mark"><Building2 size={20} /></span>
          <span className="brand-copy"><b>HOTEL<span>BI</span></b><small>INTELLIGENCE SUITE</small></span>
        </Link>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="nav-list" aria-label="Điều hướng chính">
          {NAV.map(({ label, path, icon: Icon }) => (
            <NavLink key={path} to={path} end={path === '/'} className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`} onClick={() => setSidebarOpen(false)}>
              <Icon size={18} strokeWidth={1.8} /><span>{label}</span>{path === '/' && <span className="nav-dot" />}
            </NavLink>
          ))}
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
            <label className="search-box"><Search size={16} /><input placeholder="Tìm khách sạn, báo cáo..." aria-label="Tìm kiếm" onKeyDown={(event) => { if (event.key === 'Enter' && event.currentTarget.value.trim()) notify(`Đã tìm kiếm: ${event.currentTarget.value}`); }} /></label>
            <label className="period-select"><CalendarDays size={15} /><select value={period} onChange={(event) => setPeriod(event.target.value)} aria-label="Khoảng thời gian"><option>12 tháng qua</option><option>6 tháng qua</option><option>3 tháng qua</option><option>Năm 2025</option></select><ChevronDown size={14} /></label>
            <button className="icon-button notification-button" aria-label="Thông báo" onClick={() => notify('Bạn đang xem dữ liệu mới nhất')}><Bell size={18} /><i /></button>
            <div className="user-profile"><div className="avatar">AD</div><div className="user-copy"><b>Administrator</b><small>Quản trị viên</small></div><ChevronDown size={15} /></div>
          </div>
        </header>
        <div className="page-wrap">
          <div className="demo-banner"><Sparkles size={14} /><span><b>Chế độ dữ liệu demo</b> — Toàn bộ chỉ số doanh thu, ADR, công suất và RevPAR dưới đây là số liệu mô phỏng phục vụ học tập.</span></div>
          <Routes>
            <Route path="/" element={<Dashboard period={period} />} />
            <Route path="/prices" element={<PriceAnalysis />} />
            <Route path="/revenue" element={<RevenueAnalysis />} />
            <Route path="/performance" element={<Performance />} />
            <Route path="/hotels" element={<HotelAnalysis />} />
            <Route path="/hotels/:hotelId" element={<HotelDetail />} />
            <Route path="/competitors" element={<CompetitorAnalysis notify={notify} />} />
            <Route path="/reports" element={<Reports notify={notify} />} />
            <Route path="/data" element={<DataManagement notify={notify} />} />
            <Route path="/settings" element={<SettingsPage notify={notify} />} />
            <Route path="*" element={<Dashboard period={period} />} />
          </Routes>
          <footer className="footer"><span>Hotel Business Intelligence <b>·</b> Hệ thống hỗ trợ quyết định kinh doanh</span><span>© 2025 Hotel BI <i /> Dữ liệu demo</span></footer>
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
function ChartLegend({ entries }) { return <div className="chart-legend">{entries.map(([color, label]) => <span key={label}><i style={{ background: color }} />{label}</span>)}</div>; }

function Dashboard({ period }) {
  const count = period === '3 tháng qua' ? 3 : period === '6 tháng qua' ? 6 : 12;
  const chartData = monthlyMetrics.slice(-count);
  const pricesForPeriod = priceRecords.filter((item) => item.monthIndex >= 12 - count);
  const avgPrice = Math.round(pricesForPeriod.reduce((sum, item) => sum + item.price, 0) / pricesForPeriod.length);
  const totalRevenue = chartData.reduce((sum, item) => sum + item.revenue, 0);
  const segmentData = [5, 4, 3, 2].map((stars, index) => ({
    name: `${stars} sao`,
    value: Math.round(hotels.filter((hotel) => hotel.stars === stars).length / hotels.length * 100),
    color: ['#3569e8', '#6ca6f5', '#b7d3fa', '#dce7fa'][index],
  })).filter((segment) => segment.value > 0);
  const topHotels = [...hotels].sort((a, b) => b.base - a.base).slice(0, 10).map((hotel) => ({ hotel: hotel.name.split(' ').slice(0, 2).join(' '), price: Math.round(hotel.base / 10000) / 100 }));
  const kpis = [
    { label: 'Tổng khách sạn', value: '20', unit: 'khách sạn', change: '+2 khách sạn', icon: Building2, color: 'blue' },
    { label: 'Loại phòng', value: '5', unit: 'phân loại', change: '+1 loại phòng', icon: TableProperties, color: 'violet' },
    { label: 'Giá phòng trung bình', value: compactMoney(avgPrice), unit: 'VNĐ / đêm', change: '+8,2%', icon: TrendingUp, color: 'cyan' },
    { label: 'Doanh thu phòng', value: revenueLabel(totalRevenue), unit: 'VNĐ · demo', change: '+12,4%', icon: FileBarChart2, color: 'green' },
    { label: 'Công suất phòng', value: `${Math.round(chartData.reduce((s, d) => s + d.occupancy, 0) / count)}%`, unit: 'trung bình', change: '+3,1%', icon: Users, color: 'orange' },
    { label: 'RevPAR', value: compactMoney(Math.round(chartData.reduce((s, d) => s + d.revpar, 0) / count)), unit: 'VNĐ · demo', change: '+6,7%', icon: Target, color: 'pink' },
  ];
  return <>
    <PageHeading eyebrow="TỔNG QUAN KINH DOANH" title="Chào buổi sáng, Admin" description="Đây là những gì đang diễn ra với danh mục khách sạn của bạn." action={<button className="button button-outline" onClick={() => window.print()}><Download size={15} />Xuất tổng quan</button>} />
    <div className="kpi-grid">{kpis.map(({ label, value, unit, change, icon: Icon, color }, index) => <div className="kpi-card" key={label}><div className="kpi-top"><span>{label}</span><span className={`kpi-icon ${color}`}><Icon size={17} /></span></div><div className="kpi-value">{value}</div><div className="kpi-bottom"><span>{unit}</span><span className={`trend ${index === 0 || index === 1 ? 'neutral' : ''}`}><ArrowUpRight size={13} />{change}</span></div></div>)}</div>
    <div className="dashboard-grid">
      <Panel title="Xu hướng giá phòng trung bình" subtitle="Giá trung bình theo tháng · VNĐ" className="panel-large"><ChartLegend entries={[['#3268e9', 'Giá phòng trung bình']]} /><div className="chart-area"><ResponsiveContainer width="100%" height="100%"><LineChart data={chartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 11 }} /><YAxis axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 11 }} tickFormatter={(value) => `${(value / 1000000).toFixed(0)}tr`} width={38} /><Tooltip content={<ChartTooltip />} /><Line type="monotone" dataKey="avgPrice" name="Giá phòng" stroke="#3268e9" strokeWidth={2.5} dot={{ r: 3, fill: '#fff', strokeWidth: 2 }} activeDot={{ r: 5 }} /></LineChart></ResponsiveContainer></div></Panel>
      <Panel title="Phân khúc khách sạn" subtitle="Theo hạng sao"><div className="segment-chart"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={segmentData} dataKey="value" nameKey="name" innerRadius={57} outerRadius={80} paddingAngle={4} stroke="none">{segmentData.map((item) => <Cell key={item.name} fill={item.color} />)}</Pie><Tooltip formatter={(value) => `${value}%`} /></PieChart></ResponsiveContainer><div className="donut-label"><b>20</b><span>khách sạn</span></div></div><div className="segment-legend">{segmentData.map((item) => <div key={item.name}><span><i style={{ background: item.color }} />{item.name}</span><b>{item.value}%</b></div>)}</div></Panel>
      <Panel title="Doanh thu phòng" subtitle="Doanh thu theo tháng · tỷ VNĐ" className="panel-large"><ChartLegend entries={[['#3268e9', 'Doanh thu phòng']]} /><div className="chart-area small-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={chartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 11 }} /><YAxis axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 11 }} tickFormatter={(v) => `${v}tỷ`} width={38} /><Tooltip formatter={(value) => [`${value} tỷ`, 'Doanh thu']} /><Bar dataKey="revenue" name="Doanh thu" fill="#3268e9" radius={[4, 4, 0, 0]} barSize={24} /></BarChart></ResponsiveContainer></div></Panel>
      <Panel title="Top khách sạn giá cao" subtitle="Giá phòng trung bình · triệu VNĐ"><div className="top-hotel-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={topHotels} layout="vertical" margin={{ left: 5, right: 12, top: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" horizontal={false} /><XAxis type="number" axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 10 }} tickFormatter={(v) => `${v}tr`} /><YAxis type="category" dataKey="hotel" axisLine={false} tickLine={false} tick={{ fill: '#626d80', fontSize: 10 }} width={96} /><Tooltip formatter={(value) => [`${value} triệu VNĐ`, 'Giá phòng']} /><Bar dataKey="price" fill="#4d7cf3" radius={[0, 4, 4, 0]} barSize={12} /></BarChart></ResponsiveContainer></div></Panel>
      <Panel title="Doanh thu & công suất" subtitle="Tương quan theo tháng" className="panel-full"><ChartLegend entries={[['#3268e9', 'Doanh thu (tỷ VNĐ)'], ['#44b899', 'Công suất (%)']]} /><div className="chart-area small-chart"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={chartData} margin={{ top: 10, right: 15, left: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 11 }} /><YAxis yAxisId="left" axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 11 }} tickFormatter={(v) => `${v}t`} /><YAxis yAxisId="right" orientation="right" domain={[40, 100]} axisLine={false} tickLine={false} tick={{ fill: '#929bac', fontSize: 11 }} tickFormatter={(v) => `${v}%`} /><Tooltip content={<ChartTooltip currency={false} />} /><Bar yAxisId="left" dataKey="revenue" name="Doanh thu" fill="#dce7ff" radius={[4, 4, 0, 0]} barSize={30} /><Line yAxisId="right" type="monotone" dataKey="occupancy" name="Công suất" stroke="#44b899" strokeWidth={2.5} dot={false} /></ComposedChart></ResponsiveContainer></div></Panel>
    </div>
  </>;
}

function PriceAnalysis() {
  const [city, setCity] = useState('Tất cả');
  const [stars, setStars] = useState('Tất cả');
  const [room, setRoom] = useState('Tất cả');
  const [month, setMonth] = useState('Tất cả');
  const [minPrice, setMinPrice] = useState('');
  const [maxPrice, setMaxPrice] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const filtered = useMemo(() => priceRecords.filter((row) =>
    (city === 'Tất cả' || row.city === city) &&
    (stars === 'Tất cả' || `${row.stars} sao` === stars) &&
    (room === 'Tất cả' || row.roomType === room) &&
    (month === 'Tất cả' || row.month === month) &&
    (minPrice === '' || row.price >= Number(minPrice)) &&
    (maxPrice === '' || row.price <= Number(maxPrice)) &&
    row.hotel.toLowerCase().includes(search.toLowerCase())), [city, stars, room, month, minPrice, maxPrice, search]);
  const byMonth = months.map((month, index) => { const rows = filtered.filter((row) => row.monthIndex === index); return { month, price: rows.length ? Math.round(rows.reduce((sum, row) => sum + row.price, 0) / rows.length) : 0 }; });
  const byCity = cities.map((name) => { const rows = filtered.filter((row) => row.city === name); return { city: name.replace('TP. Hồ Chí Minh', 'TP.HCM'), price: rows.length ? Math.round(rows.reduce((sum, row) => sum + row.price, 0) / rows.length) : 0 }; });
  const rows = filtered.slice((page - 1) * 10, page * 10);
  return <>
    <PageHeading eyebrow="PHÂN TÍCH GIÁ PHÒNG" title="Biến động giá phòng" description="Theo dõi mặt bằng giá và so sánh giá phòng theo khu vực, phân khúc." action={<button className="button button-outline" onClick={() => exportCsv(filtered, 'hotel-bi-gia-phong.csv')}><Download size={15} />Xuất dữ liệu</button>} />
    <div className="filter-bar"><div className="filter-title"><Filter size={15} />Bộ lọc</div><SelectFilter label="Khu vực" value={city} options={cities} onChange={(value) => { setCity(value); setPage(1); }} /><SelectFilter label="Hạng sao" value={stars} options={['2 sao', '3 sao', '4 sao', '5 sao']} onChange={(value) => { setStars(value); setPage(1); }} /><SelectFilter label="Loại phòng" value={room} options={roomTypes} onChange={(value) => { setRoom(value); setPage(1); }} /><SelectFilter label="Tháng" value={month} options={months} onChange={(value) => { setMonth(value); setPage(1); }} /><label className="filter-field"><span>Giá từ (₫)</span><input className="filter-input" type="number" min="0" value={minPrice} onChange={(event) => { setMinPrice(event.target.value); setPage(1); }} placeholder="Tối thiểu" /></label><label className="filter-field"><span>Giá đến (₫)</span><input className="filter-input" type="number" min="0" value={maxPrice} onChange={(event) => { setMaxPrice(event.target.value); setPage(1); }} placeholder="Tối đa" /></label><div className="filter-count">{filtered.length} bản ghi</div></div>
    <div className="price-chart-grid">
      <Panel title="Giá phòng trung bình theo tháng" subtitle="VNĐ / đêm"><div className="chart-area medium-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={byMonth} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={(v) => `${(v / 1000000).toFixed(0)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={34} /><Tooltip content={<ChartTooltip />} /><Line dataKey="price" name="Giá phòng" stroke="#3268e9" strokeWidth={2.5} dot={false} /></LineChart></ResponsiveContainer></div></Panel>
      <Panel title="Giá phòng theo khu vực" subtitle="VNĐ / đêm"><div className="chart-area medium-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={byCity} margin={{ top: 10, right: 5, left: 0, bottom: 0 }}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="city" tick={{ fontSize: 9, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={(v) => `${(v / 1000000).toFixed(0)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} width={34} /><Tooltip content={<ChartTooltip />} /><Bar dataKey="price" name="Giá trung bình" fill="#7298f5" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div></Panel>
    </div>
    <Panel title="Dữ liệu giá phòng chi tiết" subtitle="Dữ liệu demo mô phỏng, không đại diện giá niêm yết hiện hành" action={<label className="table-search"><Search size={14} /><input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Tìm khách sạn..." /></label>}>
      <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>ĐỊA ĐIỂM</th><th>HẠNG</th><th>LOẠI PHÒNG</th><th>GIÁ PHÒNG / ĐÊM</th><th>NGÀY GHI NHẬN</th><th>NGUỒN</th></tr></thead><tbody>{rows.map((row) => <tr key={row.id}><td><b>{row.hotel}</b></td><td>{row.city}</td><td><span className="stars">{'★'.repeat(row.stars)}</span></td><td>{row.roomType}</td><td className="money-cell">{money(row.price)} ₫</td><td>{row.date}</td><td><span className="source-tag">{row.source}</span></td></tr>)}</tbody></table>{rows.length === 0 && <div className="empty-state">Không tìm thấy dữ liệu phù hợp với bộ lọc.</div>}</div><Pagination page={page} total={filtered.length} onChange={setPage} />
    </Panel>
  </>;
}

function RevenueAnalysis() {
  const hotelRevenue = hotels.map((hotel, index) => ({ name: hotel.name.split(' ').slice(0, 2).join(' '), revenue: businessMetrics[index].revenue / 1000000000 })).sort((a, b) => b.revenue - a.revenue).slice(0, 8);
  const roomRevenue = [{ name: 'Deluxe', value: 36 }, { name: 'Suite', value: 27 }, { name: 'Ocean View', value: 18 }, { name: 'Superior', value: 13 }, { name: 'Executive', value: 6 }];
  const colors = ['#3268e9', '#5a84ef', '#80a3f4', '#adc4f8', '#d2defb'];
  const totalRevenue = monthlyMetrics.reduce((sum, item) => sum + item.revenue, 0);
  const averageRevenue = totalRevenue / monthlyMetrics.length;
  const growth = (monthlyMetrics[monthlyMetrics.length - 1].revenue / monthlyMetrics[0].revenue - 1) * 100;
  const leadingHotel = [...businessMetrics].sort((a, b) => b.revenue - a.revenue)[0];
  return <>
    <PageHeading eyebrow="PHÂN TÍCH DOANH THU" title="Tổng quan doanh thu" description="Theo dõi nguồn thu và tốc độ tăng trưởng trên toàn danh mục khách sạn." action={<button className="button button-outline" onClick={() => exportCsv(monthlyMetrics, 'hotel-bi-doanh-thu.csv')}><Download size={15} />Xuất báo cáo</button>} />
    <div className="metric-strip"><Metric label="Tổng doanh thu demo" value={`${totalRevenue.toFixed(1)} tỷ ₫`} note="Tổng hợp 12 tháng mô phỏng" /><Metric label="Tăng trưởng doanh thu" value={`${growth.toFixed(1)}%`} note="So với đầu kỳ mô phỏng" positive /><Metric label="Doanh thu trung bình / tháng" value={`${averageRevenue.toFixed(1)} tỷ ₫`} note="Dữ liệu mô phỏng" /><Metric label="Khách sạn đóng góp cao nhất" value={leadingHotel.hotel} note="Theo mô hình demo" /></div>
    <div className="dashboard-grid">
      <Panel title="Doanh thu theo thời gian" subtitle="Tỷ VNĐ · dữ liệu mô phỏng" className="panel-large"><div className="chart-area tall-chart"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={monthlyMetrics}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tick={{ fontSize: 11, fill: '#929bac' }} axisLine={false} tickLine={false} /><Tooltip formatter={(v) => [`${v} tỷ VNĐ`, 'Doanh thu']} /><Bar dataKey="revenue" name="Doanh thu" fill="#dce7ff" radius={[4, 4, 0, 0]} /><Line dataKey="revenue" name="Xu hướng" stroke="#3268e9" strokeWidth={2} dot={false} /></ComposedChart></ResponsiveContainer></div></Panel>
      <Panel title="Tỷ trọng theo loại phòng" subtitle="Tỷ lệ doanh thu · mô phỏng"><div className="segment-chart"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={roomRevenue} dataKey="value" nameKey="name" innerRadius={53} outerRadius={77} paddingAngle={3}>{roomRevenue.map((item, index) => <Cell key={item.name} fill={colors[index]} />)}</Pie><Tooltip formatter={(v) => `${v}%`} /></PieChart></ResponsiveContainer><div className="donut-label"><b>100%</b><span>doanh thu</span></div></div><div className="segment-legend">{roomRevenue.map((item, index) => <div key={item.name}><span><i style={{ background: colors[index] }} />{item.name}</span><b>{item.value}%</b></div>)}</div></Panel>
      <Panel title="Top khách sạn theo doanh thu" subtitle="Tỷ VNĐ · mô phỏng" className="panel-full"><div className="chart-area medium-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={hotelRevenue} margin={{ top: 8, right: 8, left: 0, bottom: 18 }}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="name" interval={0} angle={-20} textAnchor="end" height={52} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><Tooltip formatter={(v) => [`${v.toFixed(2)} tỷ`, 'Doanh thu']} /><Bar dataKey="revenue" name="Doanh thu" fill="#4778ed" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div></Panel>
    </div>
  </>;
}
function Metric({ label, value, note, positive }) { return <div className="metric-card"><span>{label}</span><b>{value}</b><small className={positive ? 'positive' : ''}>{positive && <ArrowUpRight size={13} />}{note}</small></div>; }

function Performance() {
  const ranked = [...businessMetrics].sort((a, b) => b.revpar - a.revpar);
  const average = (key) => Math.round(monthlyMetrics.reduce((sum, month) => sum + month[key], 0) / monthlyMetrics.length);
  const totalRevenue = monthlyMetrics.reduce((sum, month) => sum + month.revenue, 0);
  return <>
    <PageHeading eyebrow="HIỆU QUẢ KINH DOANH" title="Hiệu quả vận hành" description="Đánh giá ADR, công suất phòng và RevPAR để hỗ trợ quyết định kinh doanh." />
    <div className="metric-strip"><Metric label="ADR bình quân" value={`${money(average('adr'))} ₫`} note="Doanh thu / phòng đã bán" positive /><Metric label="Công suất phòng" value={`${average('occupancy')}%`} note="Phòng đã bán / phòng sẵn có" positive /><Metric label="RevPAR bình quân" value={`${money(average('revpar'))} ₫`} note="Doanh thu / phòng sẵn có" positive /><Metric label="Tổng doanh thu demo" value={`${totalRevenue.toFixed(1)} tỷ ₫`} note="Số liệu mô phỏng 12 tháng" /></div>
    <div className="formula-note"><span className="formula-icon"><Sparkles size={17} /></span><div><b>Cách tính các chỉ số</b><span>ADR = Doanh thu phòng / Số phòng đã bán&nbsp; · &nbsp;Occupancy = Phòng đã bán / Phòng sẵn có × 100%&nbsp; · &nbsp;RevPAR = Doanh thu phòng / Phòng sẵn có</span></div><span className="demo-label">CHỈ SỐ MÔ PHỎNG</span></div>
    <div className="dashboard-grid">
      <Panel title="Xu hướng ADR & RevPAR" subtitle="VNĐ / phòng / đêm" className="panel-large"><ChartLegend entries={[['#3268e9', 'ADR'], ['#44b899', 'RevPAR']]} /><div className="chart-area tall-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={monthlyMetrics}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={(v) => `${(v / 1000000).toFixed(0)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><Tooltip content={<ChartTooltip />} /><Line dataKey="adr" name="ADR" stroke="#3268e9" strokeWidth={2.5} dot={false} /><Line dataKey="revpar" name="RevPAR" stroke="#44b899" strokeWidth={2.5} dot={false} /></LineChart></ResponsiveContainer></div></Panel>
      <Panel title="Công suất phòng" subtitle="Tỷ lệ lấp đầy · %"><div className="chart-area tall-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={monthlyMetrics}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><Tooltip formatter={(v) => [`${v}%`, 'Công suất']} /><Bar dataKey="occupancy" name="Công suất" fill="#7bcbb3" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div></Panel>
      <Panel title="Xếp hạng RevPAR" subtitle="Top 10 khách sạn · chỉ số demo" className="panel-full"><div className="table-wrap"><table><thead><tr><th>#</th><th>KHÁCH SẠN</th><th>KHU VỰC</th><th>ADR</th><th>CÔNG SUẤT</th><th>REVPAR</th><th>DOANH THU / THÁNG</th></tr></thead><tbody>{ranked.slice(0, 10).map((hotel, index) => <tr key={hotel.hotelId}><td><span className={`rank-badge ${index < 3 ? 'top-rank' : ''}`}>{String(index + 1).padStart(2, '0')}</span></td><td><b>{hotel.hotel}</b></td><td>{hotel.city}</td><td>{money(hotel.adr)} ₫</td><td><span className="occupancy-pill">{hotel.occupancy}%</span></td><td className="money-cell">{money(hotel.revpar)} ₫</td><td>{compactMoney(hotel.revenue)}</td></tr>)}</tbody></table></div></Panel>
    </div>
  </>;
}

function HotelAnalysis() {
  const [city, setCity] = useState('Tất cả');
  const [star, setStar] = useState('Tất cả');
  const [query, setQuery] = useState('');
  const filtered = hotels.filter((hotel) => (city === 'Tất cả' || hotel.city === city) && (star === 'Tất cả' || `${hotel.stars} sao` === star) && hotel.name.toLowerCase().includes(query.toLowerCase()));
  return <>
    <PageHeading eyebrow="DANH MỤC KHÁCH SẠN" title="Phân tích khách sạn" description="Khám phá đặc điểm, giá phòng và phân khúc của các khách sạn trong bộ dữ liệu." action={<span className="result-count">{filtered.length} khách sạn</span>} />
    <div className="filter-bar"><div className="filter-title"><Filter size={15} />Lọc danh mục</div><SelectFilter label="Thành phố" value={city} options={cities} onChange={setCity} /><SelectFilter label="Hạng sao" value={star} options={['2 sao', '3 sao', '4 sao', '5 sao']} onChange={setStar} /><label className="table-search"><Search size={14} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tên khách sạn..." /></label></div>
    <div className="hotel-grid">{filtered.map((hotel) => {
      const metric = businessMetrics[hotel.id - 1];
      return <Link to={`/hotels/${hotel.id}`} className="hotel-card" key={hotel.id}><div className="hotel-cover" style={{ backgroundImage: `linear-gradient(180deg,transparent 35%,rgba(13,25,45,.62)),url(https://images.unsplash.com/${hotel.image}?auto=format&fit=crop&w=800&q=78)` }}><span className="hotel-city">{hotel.city}</span><span className="hotel-stars">{'★'.repeat(hotel.stars)}</span></div><div className="hotel-card-body"><div className="hotel-title"><h3>{hotel.name}</h3><span><Star size={13} fill="currentColor" />{hotel.rating}</span></div><p>{hotel.area}, {hotel.city}</p><div className="hotel-data"><div><small>GIÁ PHÒNG TỪ</small><b>{compactMoney(hotel.base)} ₫ <em>/ đêm</em></b></div><div><small>REVPAR · DEMO</small><b>{compactMoney(metric.revpar)} ₫</b></div></div><div className="room-chips">{hotel.roomTypes.slice(0, 3).map((type) => <span key={type}>{type}</span>)}</div></div></Link>;
    })}</div>
  </>;
}

function HotelDetail() {
  const { hotelId } = useParams();
  const hotel = hotels.find((item) => item.id === Number(hotelId));
  const navigate = useNavigate();
  if (!hotel) return <div className="empty-state detail-empty">Không tìm thấy khách sạn. <button className="text-button" onClick={() => navigate('/hotels')}>Quay lại danh sách</button></div>;
  const prices = months.map((month, index) => ({ month, price: Math.round(hotel.base * (0.91 + index * 0.009) / 10000) * 10000 }));
  const metric = businessMetrics[hotel.id - 1];
  return <>
    <button className="back-link" onClick={() => navigate('/hotels')}><ChevronLeft size={16} />Danh sách khách sạn</button>
    <PageHeading eyebrow={`${hotel.city.toUpperCase()} · ${hotel.stars} SAO`} title={hotel.name} description={`${hotel.area}, ${hotel.city} · Đánh giá ${hotel.rating}/5`} action={<span className="demo-label">DỮ LIỆU DEMO</span>} />
    <div className="detail-hero" style={{ backgroundImage: `linear-gradient(90deg,rgba(13,25,45,.76),rgba(13,25,45,.06)),url(https://images.unsplash.com/${hotel.image}?auto=format&fit=crop&w=1400&q=85)` }}><div><span>KHÁCH SẠN {hotel.stars} SAO</span><h2>{hotel.name}</h2><p>{hotel.area}, {hotel.city}</p></div></div>
    <div className="metric-strip detail-metrics"><Metric label="Giá phòng trung bình" value={`${compactMoney(hotel.base)} ₫`} note="Giá demo / đêm" /><Metric label="ADR" value={`${money(metric.adr)} ₫`} note="Chỉ số mô phỏng" /><Metric label="Công suất" value={`${metric.occupancy}%`} note="Chỉ số mô phỏng" positive /><Metric label="RevPAR" value={`${money(metric.revpar)} ₫`} note="Chỉ số mô phỏng" /></div>
    <div className="dashboard-grid"><Panel title="Xu hướng giá phòng" subtitle="Giá phòng theo tháng · VNĐ" className="panel-large"><div className="chart-area tall-chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={prices}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tickFormatter={(v) => `${(v / 1000000).toFixed(0)}tr`} tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><Tooltip content={<ChartTooltip />} /><Line dataKey="price" name="Giá phòng" stroke="#3268e9" strokeWidth={2.5} dot={false} /></LineChart></ResponsiveContainer></div></Panel><Panel title="Loại phòng" subtitle="Đang có trong dữ liệu"><div className="room-list">{hotel.roomTypes.map((type, i) => <div key={type}><span className="room-number">0{i + 1}</span><b>{type}</b><span>{compactMoney(hotel.base * (1 + i * .24))} ₫</span></div>)}</div></Panel></div>
  </>;
}

function CompetitorAnalysis({ notify }) {
  const [selected, setSelected] = useState([1, 6, 11]);
  const candidates = selected.map((id) => hotels.find((hotel) => hotel.id === id)).filter(Boolean);
  const toggle = (id) => setSelected((value) => value.includes(id) ? value.filter((item) => item !== id) : value.length < 5 ? [...value, id] : value);
  return <>
    <PageHeading eyebrow="BENCHMARK THỊ TRƯỜNG" title="So sánh cạnh tranh" description="Đối chiếu từ 2 đến 5 khách sạn theo giá phòng và chỉ số vận hành demo." />
    <Panel title="Chọn khách sạn để so sánh" subtitle={`Đã chọn ${selected.length}/5 khách sạn`}><div className="competitor-select">{hotels.map((hotel) => <button key={hotel.id} className={`competitor-chip ${selected.includes(hotel.id) ? 'selected' : ''}`} onClick={() => toggle(hotel.id)}><span className="competitor-check">{selected.includes(hotel.id) ? '✓' : '+'}</span>{hotel.name}</button>)}</div>{selected.length < 2 && <div className="inline-warning">Chọn ít nhất 2 khách sạn để bắt đầu so sánh.</div>}</Panel>
    {selected.length >= 2 && <>
      <div className="dashboard-grid comparison-grid"><Panel title="So sánh giá phòng" subtitle="Triệu VNĐ / đêm" className="panel-large"><div className="chart-area tall-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={months.map((month, index) => { const row = { month }; candidates.forEach((hotel) => { row[hotel.name] = Math.round(hotel.base * (0.91 + index * .008) / 100000) / 10; }); return row; })}><CartesianGrid stroke="#edf0f5" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><YAxis tick={{ fontSize: 10, fill: '#929bac' }} axisLine={false} tickLine={false} /><Tooltip formatter={(v) => [`${v} triệu ₫`, '']} /><Legend />{candidates.map((hotel, index) => <Bar key={hotel.id} dataKey={hotel.name} fill={['#3268e9', '#44b899', '#efaa54', '#956be4', '#ec7187'][index]} radius={[2, 2, 0, 0]} />)}</BarChart></ResponsiveContainer></div></Panel><Panel title="Hiệu quả vận hành" subtitle="Chỉ số demo"><div className="comparison-metrics">{candidates.map((hotel) => { const metric = businessMetrics[hotel.id - 1]; return <div key={hotel.id}><b>{hotel.name}</b><span><small>ADR</small>{compactMoney(metric.adr)} ₫</span><span><small>Công suất</small>{metric.occupancy}%</span><span><small>RevPAR</small>{compactMoney(metric.revpar)} ₫</span></div>; })}</div></Panel></div>
      <Panel title="Bảng so sánh chi tiết" subtitle="Giá và KPI mô phỏng"><div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>KHU VỰC</th><th>HẠNG SAO</th><th>GIÁ THẤP NHẤT</th><th>GIÁ CAO NHẤT</th><th>ADR · DEMO</th><th>OCCUPANCY · DEMO</th><th>REVPAR · DEMO</th></tr></thead><tbody>{candidates.map((hotel) => { const metric = businessMetrics[hotel.id - 1]; return <tr key={hotel.id}><td><b>{hotel.name}</b></td><td>{hotel.city}</td><td><span className="stars">{'★'.repeat(hotel.stars)}</span></td><td>{money(Math.round(hotel.base * .72))} ₫</td><td>{money(Math.round(hotel.base * 1.82))} ₫</td><td>{money(metric.adr)} ₫</td><td>{metric.occupancy}%</td><td className="money-cell">{money(metric.revpar)} ₫</td></tr>; })}</tbody></table></div></Panel>
    </>}
    <div className="page-actions"><button className="button button-primary" onClick={() => { exportCsv(candidates.map((hotel) => ({ ...hotel, ...businessMetrics[hotel.id - 1] })), 'hotel-bi-so-sanh.csv'); notify('Đã xuất dữ liệu so sánh'); }}><Download size={15} />Xuất bảng so sánh</button></div>
  </>;
}

function Reports({ notify }) {
  const [report, setReport] = useState('Tổng quan kinh doanh');
  const [hotel, setHotel] = useState('Tất cả');
  const [period, setPeriod] = useState('12 tháng qua');
  const monthCount = period === '3 tháng qua' ? 3 : period === '6 tháng qua' ? 6 : 12;
  const filteredHotelMetrics = report === 'Hiệu quả kinh doanh' || (report === 'Tổng quan kinh doanh' && hotel !== 'Tất cả');
  const data = report === 'Giá phòng'
    ? priceRecords.filter((item) => (hotel === 'Tất cả' || item.hotel === hotel) && item.monthIndex >= 12 - monthCount)
    : filteredHotelMetrics
      ? businessMetrics.filter((item) => hotel === 'Tất cả' || item.hotel === hotel)
      : monthlyMetrics.slice(-monthCount);
  const handleExport = () => { exportCsv(data, `hotel-bi-${report.toLowerCase().replaceAll(' ', '-')}.csv`); notify('Báo cáo CSV đã được tải xuống'); };
  return <>
    <PageHeading eyebrow="TRUNG TÂM BÁO CÁO" title="Báo cáo thống kê" description="Tùy chỉnh, xem trước và xuất báo cáo theo nhu cầu phân tích." />
    <Panel title="Thiết lập báo cáo" subtitle="Chọn nội dung báo cáo và phạm vi dữ liệu"><div className="report-filters"><SelectFilter label="Loại báo cáo" value={report} options={['Tổng quan kinh doanh', 'Giá phòng', 'Hiệu quả kinh doanh']} onChange={setReport} /><SelectFilter label="Khách sạn" value={hotel} options={hotels.map((item) => item.name)} onChange={setHotel} /><SelectFilter label="Khoảng thời gian" value={period} options={['12 tháng qua', '6 tháng qua', '3 tháng qua']} onChange={setPeriod} /><button className="button button-primary" onClick={() => notify(`Đã tạo báo cáo ${report}`)}><FileBarChart2 size={15} />Tạo báo cáo</button></div></Panel>
    <div className="report-summary"><div className="report-summary-icon"><FileBarChart2 size={21} /></div><div><b>{report}</b><span>Cập nhật tức thời · {data.length} bản ghi · Dữ liệu demo</span></div><div className="report-buttons"><button className="button button-outline" onClick={handleExport}><Download size={15} />Xuất Excel (CSV)</button><button className="button button-outline" onClick={() => window.print()}><Download size={15} />Xuất PDF</button></div></div>
    <Panel title="Xem trước báo cáo" subtitle={`Tổng hợp ${data.length} bản ghi`}><ReportPreview report={report} data={data} hotelMetrics={filteredHotelMetrics} /></Panel>
    <div className="report-note">Lưu ý: Xuất PDF sử dụng hộp thoại in của trình duyệt. Chọn “Save as PDF” để lưu báo cáo.</div>
  </>;
}
function ReportPreview({ report, data, hotelMetrics }) {
  if (report === 'Giá phòng') return <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>THÀNH PHỐ</th><th>HẠNG</th><th>LOẠI PHÒNG</th><th>GIÁ</th><th>NGÀY GHI NHẬN</th></tr></thead><tbody>{data.slice(0, 12).map((row) => <tr key={row.id}><td><b>{row.hotel}</b></td><td>{row.city}</td><td>{row.stars} sao</td><td>{row.roomType}</td><td>{money(row.price)} ₫</td><td>{row.date}</td></tr>)}</tbody></table></div>;
  if (hotelMetrics) return <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>THÀNH PHỐ</th><th>ADR</th><th>CÔNG SUẤT</th><th>REVPAR</th><th>DOANH THU / THÁNG</th></tr></thead><tbody>{data.map((row) => <tr key={row.hotelId}><td><b>{row.hotel}</b></td><td>{row.city}</td><td>{money(row.adr)} ₫</td><td>{row.occupancy}%</td><td>{money(row.revpar)} ₫</td><td>{compactMoney(row.revenue)} ₫</td></tr>)}</tbody></table></div>;
  return <div className="table-wrap"><table><thead><tr><th>THÁNG</th><th>DOANH THU</th><th>ADR</th><th>CÔNG SUẤT</th><th>REVPAR</th><th>GIÁ PHÒNG TB</th></tr></thead><tbody>{data.map((row) => <tr key={row.month}><td><b>{row.month}</b></td><td>{row.revenue} tỷ ₫</td><td>{money(row.adr)} ₫</td><td>{row.occupancy}%</td><td>{money(row.revpar)} ₫</td><td>{money(row.avgPrice)} ₫</td></tr>)}</tbody></table></div>;
}

function DataManagement({ notify }) {
  const [data, setData] = useState(priceRecords);
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [modal, setModal] = useState(null);
  const [importing, setImporting] = useState(false);
  const filtered = data.filter((row) => row.hotel.toLowerCase().includes(query.toLowerCase()) || row.city.toLowerCase().includes(query.toLowerCase()) || row.roomType.toLowerCase().includes(query.toLowerCase()));
  const pageRows = filtered.slice((page - 1) * 10, page * 10);
  const save = (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const selectedHotel = hotels.find((item) => item.name === form.get('hotel'));
    const record = { id: modal?.id || `new-${Date.now()}`, hotelId: selectedHotel.id, hotel: selectedHotel.name, city: selectedHotel.city, area: selectedHotel.area, stars: selectedHotel.stars, roomType: form.get('roomType'), price: Number(form.get('price')), date: form.get('date'), source: 'Dữ liệu nhập mẫu', month: 'T.01', monthIndex: 0 };
    setData((value) => modal?.id ? value.map((row) => row.id === modal.id ? record : row) : [record, ...value]);
    setPage(1);
    setModal(null);
    notify(modal?.id ? 'Đã cập nhật bản ghi' : 'Đã thêm bản ghi mới');
  };
  const importCsv = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setImporting(true);
    try {
      let rows;
      if (/\.xlsx$/i.test(file.name)) {
        const readXlsxFile = (await import('read-excel-file/browser')).default;
        rows = await readXlsxFile(file);
      } else {
        const text = await file.text();
        rows = text.split(/\r?\n/).filter(Boolean).map((line) => line.split(',').map((field) => field.trim().replace(/^"|"$/g, '')));
      }
      if (!rows.length) throw new Error('Tệp không có dữ liệu.');
      const headers = rows[0].map((cell) => String(cell ?? '').trim().toLowerCase());
      const columnIndex = (names) => headers.findIndex((header) => names.some((name) => header.includes(name)));
      const hotelColumn = columnIndex(['hotel', 'khách sạn', 'khach san']);
      const roomColumn = columnIndex(['roomtype', 'room type', 'loại phòng', 'loai phong']);
      const priceColumn = columnIndex(['price', 'giá', 'gia']);
      const dateColumn = columnIndex(['date', 'ngày', 'ngay']);
      if (hotelColumn < 0 || roomColumn < 0 || priceColumn < 0) {
        throw new Error('Thiếu cột bắt buộc. Cần có: hotel, roomType, price; date là tùy chọn.');
      }
      const imported = rows.slice(1).map((cells, index) => {
        const hotelName = String(cells[hotelColumn] ?? '').trim();
        const roomType = String(cells[roomColumn] ?? '').trim();
        const rawPrice = cells[priceColumn];
        const rawDate = dateColumn < 0 ? '' : cells[dateColumn];
        const date = rawDate instanceof Date
          ? rawDate.toISOString().slice(0, 10)
          : String(rawDate || '2025-01-15').trim();
        const hotel = hotels.find((item) => item.name.toLowerCase() === hotelName.toLowerCase());
        const price = typeof rawPrice === 'number' ? rawPrice : Number(String(rawPrice ?? '').replace(/[^\d-]/g, ''));
        if (!hotel || !Number.isFinite(price) || price <= 0) return null;
        const monthIndex = Math.max(0, Number(date.match(/^\d{4}-(\d{2})/)?.[1] || 1) - 1);
        return { id: `import-${Date.now()}-${index}`, hotelId: hotel.id, hotel: hotel.name, city: hotel.city, area: hotel.area, stars: hotel.stars, roomType: roomType || 'Deluxe', price, date, source: file.name, month: months[monthIndex] || 'T.01', monthIndex };
      }).filter(Boolean);
      if (!imported.length) throw new Error('Không có dòng hợp lệ. Tên khách sạn phải trùng với danh mục demo và giá phải lớn hơn 0.');
      setData((value) => [...imported, ...value]);
      setPage(1);
      notify(`Đã nhập ${imported.length} bản ghi từ ${file.name}`);
    } catch (error) {
      notify(error.message || 'Không thể đọc tệp CSV', 'error');
    } finally {
      setImporting(false);
      event.target.value = '';
    }
  };
  const duplicates = data.length - new Set(data.map((row) => `${row.hotelId}|${row.roomType}|${row.date}`)).size;
  return <>
    <PageHeading eyebrow="QUẢN TRỊ DỮ LIỆU" title="Quản lý dữ liệu" description="Tìm kiếm, chỉnh sửa và nhập dữ liệu phòng — sẵn sàng mở rộng kết nối cơ sở dữ liệu." action={<button className="button button-primary" onClick={() => setModal({})}><Plus size={16} />Thêm bản ghi</button>} />
    <div className="data-stats"><Metric label="Tổng số bản ghi" value={money(data.length)} note="Dữ liệu giá phòng demo" /><Metric label="Khách sạn" value="20" note="6 thành phố" /><Metric label="Bản ghi trùng lặp" value={money(duplicates)} note="Theo khách sạn, loại phòng, ngày" /><Metric label="Dữ liệu thiếu" value="0" note="Trên các trường bắt buộc" positive /></div>
    <Panel title="Kho dữ liệu giá phòng" subtitle={`${filtered.length} bản ghi phù hợp`} action={<div className="data-actions"><label className="table-search"><Search size={14} /><input value={query} onChange={(event) => { setQuery(event.target.value); setPage(1); }} placeholder="Tìm kiếm dữ liệu..." /></label><label className="button button-outline upload-button"><Upload size={15} />{importing ? 'Đang nhập...' : 'Import CSV/Excel'}<input type="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={importCsv} disabled={importing} hidden /></label><button className="button button-outline" onClick={() => exportCsv(data, 'hotel-bi-du-lieu-gia-phong.csv')}><Download size={15} />Export CSV</button></div>}>
      <div className="table-wrap"><table><thead><tr><th>KHÁCH SẠN</th><th>THÀNH PHỐ</th><th>HẠNG</th><th>LOẠI PHÒNG</th><th>GIÁ / ĐÊM</th><th>NGÀY</th><th>NGUỒN</th><th>THAO TÁC</th></tr></thead><tbody>{pageRows.map((row) => <tr key={row.id}><td><b>{row.hotel}</b></td><td>{row.city}</td><td>{row.stars} sao</td><td>{row.roomType}</td><td className="money-cell">{money(row.price)} ₫</td><td>{row.date}</td><td><span className="source-tag">{row.source}</span></td><td><div className="row-actions"><button aria-label="Chỉnh sửa" title="Chỉnh sửa" onClick={() => setModal(row)}><SlidersHorizontal size={15} /></button><button className="delete-action" aria-label="Xóa" title="Xóa" onClick={() => { if (window.confirm(`Xóa bản ghi ${row.hotel} — ${row.roomType}?`)) { setData((value) => value.filter((item) => item.id !== row.id)); notify('Đã xóa bản ghi'); } }}><X size={15} /></button></div></td></tr>)}</tbody></table>{pageRows.length === 0 && <div className="empty-state">Không có dữ liệu phù hợp.</div>}</div>
      <Pagination page={page} total={filtered.length} onChange={setPage} />
    </Panel>
    {modal && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setModal(null); }}><form className="modal-card" onSubmit={save}><div className="modal-title"><div><small>QUẢN LÝ DỮ LIỆU</small><h2>{modal.id ? 'Chỉnh sửa bản ghi' : 'Thêm bản ghi giá phòng'}</h2></div><button type="button" className="icon-button" onClick={() => setModal(null)} aria-label="Đóng"><X size={18} /></button></div><label>Khách sạn<select name="hotel" defaultValue={modal.hotel || hotels[0].name}>{hotels.map((item) => <option key={item.id}>{item.name}</option>)}</select></label><div className="form-two"><label>Loại phòng<select name="roomType" defaultValue={modal.roomType || 'Deluxe'}>{roomTypes.map((type) => <option key={type}>{type}</option>)}</select></label><label>Giá phòng (VNĐ)<input name="price" type="number" min="1" defaultValue={modal.price || 2500000} required /></label></div><label>Ngày ghi nhận<input name="date" type="date" defaultValue={modal.date || '2025-01-15'} required /></label><div className="modal-actions"><button className="button button-outline" type="button" onClick={() => setModal(null)}>Hủy</button><button className="button button-primary" type="submit">{modal.id ? 'Lưu thay đổi' : 'Thêm dữ liệu'}</button></div></form></div>}
  </>;
}

function SettingsPage({ notify }) {
  const [compact, setCompact] = useState(false);
  const [notifications, setNotifications] = useState(true);
  return <>
    <PageHeading eyebrow="TÙY CHỈNH HỆ THỐNG" title="Cài đặt" description="Quản lý tùy chọn giao diện và trải nghiệm Hotel BI." />
    <Panel title="Tùy chọn giao diện" subtitle="Các thiết lập được áp dụng trong phiên hiện tại"><div className="settings-list"><div><span><b>Giao diện thu gọn</b><small>Hiển thị thêm nội dung trên màn hình</small></span><button className={`toggle ${compact ? 'on' : ''}`} onClick={() => setCompact(!compact)} aria-label="Bật giao diện thu gọn"><i /></button></div><div><span><b>Thông báo trong ứng dụng</b><small>Nhận thông tin khi thao tác hoàn tất</small></span><button className={`toggle ${notifications ? 'on' : ''}`} onClick={() => setNotifications(!notifications)} aria-label="Bật thông báo"><i /></button></div><div><span><b>Đơn vị tiền tệ</b><small>Đơn vị hiển thị giá phòng và doanh thu</small></span><span className="setting-value">Việt Nam đồng (₫)</span></div><div><span><b>Chế độ dữ liệu</b><small>Nguồn dữ liệu hiện tại của hệ thống</small></span><span className="demo-label">DEMO</span></div></div><div className="settings-save"><button className="button button-primary" onClick={() => notify('Đã lưu tùy chọn trong phiên hiện tại')}>Lưu tùy chọn</button></div></Panel>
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
