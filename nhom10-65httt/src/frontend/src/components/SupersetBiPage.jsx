import React, { useMemo, useState } from 'react';
import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import {
  ExternalLink, Globe, LayoutDashboard, RefreshCw, Search, Server, SlidersHorizontal,
} from 'lucide-react';
import { useHotelData } from '../data/HotelDataProvider';

const CONFIGURED_SUPERSET_URL = (import.meta.env.VITE_SUPERSET_URL || '').trim().replace(/\/+$/, '');
const DEFAULT_SUPERSET_URL = CONFIGURED_SUPERSET_URL || 'http://localhost:8088';
const HAS_REMOTE_SUPERSET = Boolean(CONFIGURED_SUPERSET_URL && !/localhost|127\.0\.0\.1/i.test(CONFIGURED_SUPERSET_URL));

const SUPERSET_COLORS = ['#1fa8c9', '#454e7c', '#5ac189', '#ff7f44', '#666666', '#e04355'];

const SUPERSET_DASHBOARDS = [
  {
    id: 'market',
    slug: 'hotel-market-overview',
    title: 'Tổng quan thị trường & Giá phòng',
    subtitle: '4 biểu đồ Superset: Giá TB theo thành phố, phân bổ hạng sao, xu hướng giá 12 tháng & Top 10 khách sạn.',
    badge: 'View: v_superset_price_detail',
  },
  {
    id: 'performance',
    slug: 'hotel-performance-kpi',
    title: 'Hiệu quả vận hành (Occupancy, ADR, RevPAR)',
    subtitle: '4 biểu đồ Superset: Doanh thu 12 tháng, Công suất phòng TB, Top 10 RevPAR & bảng KPI theo thành phố.',
    badge: 'View: v_superset_kpi_monthly',
  },
];

const fmtNum = (value, digits = 2) => Number(value || 0).toLocaleString('vi-VN', {
  minimumFractionDigits: digits,
  maximumFractionDigits: digits,
});

export default function SupersetBiPage() {
  const { hotels, priceRecords, performanceRecords } = useHotelData();
  const [activeId, setActiveId] = useState(SUPERSET_DASHBOARDS[0].id);
  const [viewMode, setViewMode] = useState(HAS_REMOTE_SUPERSET ? 'iframe' : 'web');
  const [baseUrl, setBaseUrl] = useState(DEFAULT_SUPERSET_URL);
  const [draftUrl, setDraftUrl] = useState(DEFAULT_SUPERSET_URL);
  const [reloadKey, setReloadKey] = useState(0);
  const [showConfig, setShowConfig] = useState(false);
  const [cityFilter, setCityFilter] = useState('Tất cả');
  const [tableSearch, setTableSearch] = useState('');

  const active = SUPERSET_DASHBOARDS.find((item) => item.id === activeId) || SUPERSET_DASHBOARDS[0];
  const embedUrl = `${baseUrl}/superset/dashboard/${active.slug}/?standalone=2`;
  const directUrl = `${baseUrl}/superset/dashboard/${active.slug}/`;

  const cities = useMemo(
    () => [...new Set(hotels.map((h) => h.city).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'vi')),
    [hotels],
  );

  // Tập dữ liệu đã lọc theo thành phố (giống Cross-Filter trên Superset)
  const filteredHotels = useMemo(
    () => (cityFilter === 'Tất cả' ? hotels : hotels.filter((h) => h.city === cityFilter)),
    [hotels, cityFilter],
  );
  const allowedHotelIds = useMemo(() => new Set(filteredHotels.map((h) => h.id)), [filteredHotels]);
  const filteredPrices = useMemo(
    () => priceRecords.filter((p) => allowedHotelIds.has(p.hotelId)),
    [priceRecords, allowedHotelIds],
  );
  const filteredPerformance = useMemo(
    () => performanceRecords.filter((p) => allowedHotelIds.has(p.hotelId)),
    [performanceRecords, allowedHotelIds],
  );

  // --- Tính toán 4 biểu đồ Dashboard 1 (v_superset_price_detail) ---
  const priceByCity = useMemo(() => {
    const map = new Map();
    for (const p of filteredPrices) {
      if (!p.city || !Number.isFinite(p.price)) continue;
      const cur = map.get(p.city) || { sum: 0, count: 0 };
      cur.sum += p.price;
      cur.count += 1;
      map.set(p.city, cur);
    }
    return [...map.entries()]
      .map(([city, v]) => ({ city, avgMillion: Number((v.sum / v.count / 1e6).toFixed(2)) }))
      .sort((a, b) => b.avgMillion - a.avgMillion)
      .slice(0, 15);
  }, [filteredPrices]);

  const starDistribution = useMemo(() => {
    const map = new Map();
    for (const h of filteredHotels) {
      const label = `${h.stars || 0} sao`;
      map.set(label, (map.get(label) || 0) + 1);
    }
    const total = filteredHotels.length || 1;
    return [...map.entries()]
      .map(([name, value]) => ({ name, value, pct: Number(((value / total) * 100).toFixed(1)) }))
      .sort((a, b) => b.value - a.value);
  }, [filteredHotels]);

  const priceByMonth = useMemo(() => {
    const map = new Map();
    for (const p of filteredPrices) {
      const m = (p.date || '').slice(0, 7);
      if (!m || !Number.isFinite(p.price)) continue;
      const cur = map.get(m) || { sum: 0, count: 0 };
      cur.sum += p.price;
      cur.count += 1;
      map.set(m, cur);
    }
    return [...map.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([month, v]) => ({ month, avgMillion: Number((v.sum / v.count / 1e6).toFixed(2)) }));
  }, [filteredPrices]);

  const topPriceHotels = useMemo(() => {
    const map = new Map();
    for (const p of filteredPrices) {
      const cur = map.get(p.hotelId) || { hotel: p.hotel, city: p.city, stars: p.stars, sum: 0, count: 0 };
      cur.sum += p.price;
      cur.count += 1;
      map.set(p.hotelId, cur);
    }
    const q = tableSearch.trim().toLowerCase();
    return [...map.values()]
      .map((item) => ({ ...item, avgMillion: Number((item.sum / item.count / 1e6).toFixed(2)) }))
      .filter((item) => !q || item.hotel.toLowerCase().includes(q) || item.city.toLowerCase().includes(q))
      .sort((a, b) => b.avgMillion - a.avgMillion)
      .slice(0, 10);
  }, [filteredPrices, tableSearch]);

  // --- Tính toán 4 biểu đồ Dashboard 2 (v_superset_kpi_monthly) ---
  const kpiByMonth = useMemo(() => {
    const map = new Map();
    for (const p of filteredPerformance) {
      const m = (p.month || '').slice(0, 7);
      if (!m) continue;
      const cur = map.get(m) || { rev: 0, avail: 0, sold: 0 };
      cur.rev += Number(p.roomRevenue || 0);
      cur.avail += Number(p.roomsAvailable || 0);
      cur.sold += Number(p.roomsSold || 0);
      map.set(m, cur);
    }
    return [...map.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([month, v]) => ({
        month,
        revenueBillion: Number((v.rev / 1e9).toFixed(1)),
        occupancyPct: v.avail > 0 ? Number(((v.sold / v.avail) * 100).toFixed(2)) : 0,
      }));
  }, [filteredPerformance]);

  const topRevparHotels = useMemo(() => {
    const map = new Map();
    for (const p of filteredPerformance) {
      const cur = map.get(p.hotelId) || { hotel: p.hotel, rev: 0, avail: 0 };
      cur.rev += Number(p.roomRevenue || 0);
      cur.avail += Number(p.roomsAvailable || 0);
      map.set(p.hotelId, cur);
    }
    return [...map.values()]
      .map((item) => ({
        hotel: item.hotel.length > 26 ? `${item.hotel.slice(0, 24)}…` : item.hotel,
        fullHotel: item.hotel,
        revparMillion: item.avail > 0 ? Number((item.rev / item.avail / 1e6).toFixed(2)) : 0,
      }))
      .sort((a, b) => b.revparMillion - a.revparMillion)
      .slice(0, 10);
  }, [filteredPerformance]);

  const cityKpiTable = useMemo(() => {
    const map = new Map();
    for (const p of filteredPerformance) {
      if (!p.city) continue;
      const cur = map.get(p.city) || { city: p.city, rev: 0, avail: 0, sold: 0 };
      cur.rev += Number(p.roomRevenue || 0);
      cur.avail += Number(p.roomsAvailable || 0);
      cur.sold += Number(p.roomsSold || 0);
      map.set(p.city, cur);
    }
    const q = tableSearch.trim().toLowerCase();
    return [...map.values()]
      .map((v) => ({
        city: v.city,
        occupancyPct: v.avail > 0 ? Number(((v.sold / v.avail) * 100).toFixed(2)) : 0,
        revparMillion: v.avail > 0 ? Number((v.rev / v.avail / 1e6).toFixed(2)) : 0,
        revenueBillion: Number((v.rev / 1e9).toFixed(2)),
      }))
      .filter((row) => !q || row.city.toLowerCase().includes(q))
      .sort((a, b) => b.revenueBillion - a.revenueBillion);
  }, [filteredPerformance, tableSearch]);

  const applyUrl = (event) => {
    event.preventDefault();
    const cleaned = draftUrl.trim().replace(/\/+$/, '');
    if (cleaned) {
      setBaseUrl(cleaned);
      setViewMode('iframe');
      setReloadKey((k) => k + 1);
    }
  };

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">APACHE SUPERSET BI DASHBOARD</div>
          <h1>Dashboard Apache Superset</h1>
          <p>
            Hiển thị trực tiếp 2 Dashboard BI (8 biểu đồ tương tác) từ dữ liệu Supabase ngay trên web — không cần bật Docker; hỗ trợ chuyển sang chế độ nhúng <code>iframe</code> khi kết nối Apache Superset Server.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
          <div className="segmented-toggle" role="group" aria-label="Chế độ hiển thị Superset">
            <button
              type="button"
              className={viewMode === 'web' ? 'active' : ''}
              onClick={() => setViewMode('web')}
            >
              <Globe size={14} style={{ marginRight: 5, verticalAlign: '-2px' }} />
              Web BI (Không cần Docker)
            </button>
            <button
              type="button"
              className={viewMode === 'iframe' ? 'active' : ''}
              onClick={() => setViewMode('iframe')}
            >
              <Server size={14} style={{ marginRight: 5, verticalAlign: '-2px' }} />
              Superset Server (iframe)
            </button>
          </div>
          {viewMode === 'iframe' && (
            <>
              <button type="button" className="button button-outline" onClick={() => setShowConfig((v) => !v)}>
                <SlidersHorizontal size={15} />
                Cấu hình URL
              </button>
              <button type="button" className="button button-outline" onClick={() => setReloadKey((k) => k + 1)}>
                <RefreshCw size={15} />
                Tải lại
              </button>
              <a className="button button-primary" href={directUrl} target="_blank" rel="noreferrer">
                <ExternalLink size={15} />
                Mở trên Superset
              </a>
            </>
          )}
        </div>
      </div>

      {viewMode === 'iframe' && showConfig && (
        <section className="panel" style={{ marginBottom: '16px' }}>
          <form onSubmit={applyUrl} style={{ display: 'flex', gap: '10px', alignItems: 'center', flexWrap: 'wrap' }}>
            <label style={{ fontWeight: 600, fontSize: '13px' }}>Superset Server URL:</label>
            <input
              className="filter-input"
              style={{ flex: '1 1 280px', maxWidth: '460px' }}
              value={draftUrl}
              onChange={(e) => setDraftUrl(e.target.value)}
              placeholder="http://localhost:8088 hoặc https://your-superset-domain"
            />
            <button type="submit" className="button button-primary">Áp dụng</button>
            <span style={{ fontSize: '12px', color: '#64748b' }}>
              Mặc định đọc từ <code>VITE_SUPERSET_URL</code>. Nếu không chạy Docker, chuyển về tab <b>Web BI</b> để xem trực tiếp.
            </span>
          </form>
        </section>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '12px', marginBottom: '16px' }}>
        {SUPERSET_DASHBOARDS.map((dash) => {
          const isActive = dash.id === active.id;
          return (
            <button
              key={dash.id}
              type="button"
              onClick={() => { setActiveId(dash.id); setTableSearch(''); }}
              className="panel"
              style={{
                textAlign: 'left',
                cursor: 'pointer',
                border: isActive ? '2px solid #2563eb' : '1px solid #e2e8f0',
                padding: '14px 16px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                <LayoutDashboard size={16} color={isActive ? '#2563eb' : '#64748b'} />
                <strong style={{ fontSize: '14px' }}>{dash.title}</strong>
              </div>
              <div style={{ fontSize: '12.5px', color: '#64748b', marginBottom: '6px' }}>{dash.subtitle}</div>
              <span style={{ fontSize: '11px', color: '#2563eb', fontWeight: 600 }}>{dash.badge}</span>
            </button>
          );
        })}
      </div>

      {viewMode === 'iframe' ? (
        <section className="panel" style={{ padding: '12px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', flexWrap: 'wrap', gap: '8px' }}>
            <div>
              <h2 style={{ margin: 0, fontSize: '16px' }}>{active.title}</h2>
              <p style={{ margin: '2px 0 0', fontSize: '12px', color: '#64748b' }}>
                Nguồn nhúng: <code>{embedUrl}</code>
              </p>
            </div>
            <span className="source-tag">Apache Superset 4.1 (iframe)</span>
          </div>
          <div style={{ width: '100%', height: '820px', borderRadius: '10px', overflow: 'hidden', border: '1px solid #e2e8f0', background: '#f8fafc' }}>
            <iframe
              key={`${active.slug}-${baseUrl}-${reloadKey}`}
              src={embedUrl}
              title={active.title}
              style={{ width: '100%', height: '100%', border: 0 }}
              allowFullScreen
            />
          </div>
        </section>
      ) : (
        <>
          <div className="filter-bar" style={{ marginBottom: '16px' }}>
            <div className="filter-title">Bộ lọc Superset BI</div>
            <label className="filter-field">
              <span>Thành phố</span>
              <div className="filter-select">
                <select value={cityFilter} onChange={(e) => setCityFilter(e.target.value)}>
                  <option value="Tất cả">Tất cả ({cities.length} thành phố)</option>
                  {cities.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
            </label>
            <div className="filter-count">
              {filteredHotels.length} KS · {filteredPrices.length} snapshot · {filteredPerformance.length} kỳ KPI
            </div>
          </div>

          {active.id === 'market' ? (
            <div className="dashboard-grid">
              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Giá phòng TB theo Thành phố (Triệu VNĐ)</h2>
                    <p>Top 15 thành phố · chuẩn lược đồ Superset <code>v_superset_price_detail</code></p>
                  </div>
                  <span className="source-tag">Bar Chart</span>
                </div>
                <div style={{ width: '100%', height: '340px' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={priceByCity} layout="vertical" margin={{ top: 4, right: 20, left: 16, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                      <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}tr`} />
                      <YAxis type="category" dataKey="city" width={115} tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(v) => [`${fmtNum(v)} triệu VNĐ`, 'Giá TB']} />
                      <Bar dataKey="avgMillion" fill={SUPERSET_COLORS[0]} radius={[0, 4, 4, 0]} barSize={15} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Phân bổ Khách sạn theo Hạng sao</h2>
                    <p>Tổng {filteredHotels.length} cơ sở lưu trú trong phạm vi lọc</p>
                  </div>
                  <span className="source-tag">Donut Chart</span>
                </div>
                <div style={{ width: '100%', height: '270px' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={starDistribution}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={62}
                        outerRadius={95}
                        paddingAngle={3}
                        label={({ name, pct }) => `${name} (${pct}%)`}
                      >
                        {starDistribution.map((entry, idx) => (
                          <Cell key={entry.name} fill={SUPERSET_COLORS[idx % SUPERSET_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(v, name, props) => [`${v} khách sạn (${props.payload.pct}%)`, name]} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <div style={{ display: 'flex', justifyContent: 'center', gap: '16px', flexWrap: 'wrap', fontSize: '12.5px' }}>
                  {starDistribution.map((item, idx) => (
                    <span key={item.name} style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                      <i style={{ width: 10, height: 10, borderRadius: '50%', background: SUPERSET_COLORS[idx % SUPERSET_COLORS.length], display: 'inline-block' }} />
                      <b>{item.name}:</b> {item.value} KS ({item.pct}%)
                    </span>
                  ))}
                </div>
              </section>

              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Xu hướng giá phòng trung bình theo tháng</h2>
                    <p>Đơn vị: Triệu VNĐ / đêm · Chuỗi thời gian 12 tháng</p>
                  </div>
                  <span className="source-tag">Line Chart</span>
                </div>
                <div style={{ width: '100%', height: '320px' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={priceByMonth} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}tr`} />
                      <Tooltip formatter={(v) => [`${fmtNum(v)} triệu VNĐ`, 'Giá TB']} />
                      <Line type="monotone" dataKey="avgMillion" stroke={SUPERSET_COLORS[1]} strokeWidth={2.5} dot={{ r: 3.5 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Top 10 Khách sạn giá trung bình cao nhất</h2>
                    <p>Sắp xếp giảm dần theo giá trung bình quan sát</p>
                  </div>
                  <label className="table-search">
                    <Search size={14} />
                    <input value={tableSearch} onChange={(e) => setTableSearch(e.target.value)} placeholder="Tìm khách sạn..." />
                  </label>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>KHÁCH SẠN</th>
                        <th>THÀNH PHỐ</th>
                        <th>HẠNG</th>
                        <th>GIÁ TB (TR VNĐ)</th>
                        <th>SNAPSHOT</th>
                      </tr>
                    </thead>
                    <tbody>
                      {topPriceHotels.map((row) => (
                        <tr key={row.hotel}>
                          <td><b>{row.hotel}</b></td>
                          <td>{row.city}</td>
                          <td>{row.stars} sao</td>
                          <td className="money-cell">{fmtNum(row.avgMillion)} tr</td>
                          <td>{row.count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          ) : (
            <div className="dashboard-grid">
              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Tổng doanh thu phòng theo tháng (Tỷ VNĐ)</h2>
                    <p>Chuẩn lược đồ Superset <code>v_superset_kpi_monthly</code></p>
                  </div>
                  <span className="source-tag">Bar Chart</span>
                </div>
                <div style={{ width: '100%', height: '320px' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={kpiByMonth} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}tỷ`} />
                      <Tooltip formatter={(v) => [`${fmtNum(v, 1)} tỷ VNĐ`, 'Doanh thu']} />
                      <Bar dataKey="revenueBillion" fill={SUPERSET_COLORS[0]} radius={[4, 4, 0, 0]} barSize={22} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Công suất phòng trung bình theo tháng (%)</h2>
                    <p>Occupancy Rate = Phòng đã bán / Phòng khả dụng × 100%</p>
                  </div>
                  <span className="source-tag">Line Chart</span>
                </div>
                <div style={{ width: '100%', height: '320px' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={kpiByMonth} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis domain={[40, 100]} tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                      <Tooltip formatter={(v) => [`${fmtNum(v)}%`, 'Occupancy']} />
                      <Line type="monotone" dataKey="occupancyPct" stroke={SUPERSET_COLORS[2]} strokeWidth={2.5} dot={{ r: 3.5 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Top 10 Khách sạn theo RevPAR (Triệu VNĐ)</h2>
                    <p>RevPAR = Doanh thu phòng / Số đêm phòng khả dụng</p>
                  </div>
                  <span className="source-tag">Bar Chart</span>
                </div>
                <div style={{ width: '100%', height: '340px' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={topRevparHotels} layout="vertical" margin={{ top: 4, right: 20, left: 12, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                      <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}tr`} />
                      <YAxis type="category" dataKey="hotel" width={160} tick={{ fontSize: 10.5 }} />
                      <Tooltip formatter={(v, _n, props) => [`${fmtNum(v)} triệu VNĐ`, props.payload.fullHotel]} />
                      <Bar dataKey="revparMillion" fill={SUPERSET_COLORS[3]} radius={[0, 4, 4, 0]} barSize={16} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Bảng tổng hợp KPI vận hành theo Thành phố</h2>
                    <p>{cityKpiTable.length} tỉnh/thành phố · sắp xếp theo tổng doanh thu</p>
                  </div>
                  <label className="table-search">
                    <Search size={14} />
                    <input value={tableSearch} onChange={(e) => setTableSearch(e.target.value)} placeholder="Tìm thành phố..." />
                  </label>
                </div>
                <div className="table-wrap" style={{ maxHeight: '340px', overflowY: 'auto' }}>
                  <table>
                    <thead>
                      <tr>
                        <th>THÀNH PHỐ</th>
                        <th>OCCUPANCY TB (%)</th>
                        <th>REVPAR TB (TR)</th>
                        <th>DOANH THU (TỶ)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {cityKpiTable.map((row) => (
                        <tr key={row.city}>
                          <td><b>{row.city}</b></td>
                          <td>{fmtNum(row.occupancyPct)}%</td>
                          <td className="money-cell">{fmtNum(row.revparMillion)} tr</td>
                          <td>{fmtNum(row.revenueBillion)} tỷ</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          )}
        </>
      )}
    </>
  );
}
