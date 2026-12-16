import React, { useState } from 'react';
import { ExternalLink, LayoutDashboard, RefreshCw, SlidersHorizontal } from 'lucide-react';

const DEFAULT_SUPERSET_URL = (import.meta.env.VITE_SUPERSET_URL || 'http://localhost:8088').replace(/\/+$/, '');

const SUPERSET_DASHBOARDS = [
  {
    id: 'market',
    slug: 'hotel-market-overview',
    title: 'Tổng quan thị trường & Giá phòng',
    subtitle: '4 biểu đồ Apache Superset: Giá TB theo 21 thành phố, phân bổ hạng sao, xu hướng giá 12 tháng & Top 10 khách sạn.',
    badge: 'Dataset: v_superset_price_detail (600 snapshots)',
  },
  {
    id: 'performance',
    slug: 'hotel-performance-kpi',
    title: 'Hiệu quả vận hành (Occupancy, ADR, RevPAR)',
    subtitle: '4 biểu đồ Apache Superset: Doanh thu 12 tháng, Công suất phòng TB, Top 10 RevPAR & bảng KPI theo thành phố.',
    badge: 'Dataset: v_superset_kpi_monthly (600 kỳ tháng)',
  },
];

export default function SupersetBiPage() {
  const [activeId, setActiveId] = useState(SUPERSET_DASHBOARDS[0].id);
  const [baseUrl, setBaseUrl] = useState(DEFAULT_SUPERSET_URL);
  const [draftUrl, setDraftUrl] = useState(DEFAULT_SUPERSET_URL);
  const [reloadKey, setReloadKey] = useState(0);
  const [showConfig, setShowConfig] = useState(false);

  const active = SUPERSET_DASHBOARDS.find((item) => item.id === activeId) || SUPERSET_DASHBOARDS[0];
  const embedUrl = `${baseUrl}/superset/dashboard/${active.slug}/?standalone=2`;
  const directUrl = `${baseUrl}/superset/dashboard/${active.slug}/`;

  const applyUrl = (event) => {
    event.preventDefault();
    const cleaned = draftUrl.trim().replace(/\/+$/, '');
    if (cleaned) {
      setBaseUrl(cleaned);
      setReloadKey((k) => k + 1);
    }
  };

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">APACHE SUPERSET EMBEDDED BI</div>
          <h1>Dashboard Apache Superset</h1>
          <p>Nhúng trực tiếp các Dashboard phân tích đa chiều từ Apache Superset kết nối dữ liệu Hotel BI (50 khách sạn, 600 snapshot giá, 600 kỳ vận hành).</p>
        </div>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <button className="button button-outline" onClick={() => setShowConfig((v) => !v)}>
            <SlidersHorizontal size={15} />
            Cấu hình URL
          </button>
          <button className="button button-outline" onClick={() => setReloadKey((k) => k + 1)}>
            <RefreshCw size={15} />
            Tải lại
          </button>
          <a className="button button-primary" href={directUrl} target="_blank" rel="noreferrer">
            <ExternalLink size={15} />
            Mở trên Superset
          </a>
        </div>
      </div>

      {showConfig && (
        <section className="panel" style={{ marginBottom: '16px' }}>
          <form onSubmit={applyUrl} style={{ display: 'flex', gap: '10px', alignItems: 'center', flexWrap: 'wrap' }}>
            <label style={{ fontWeight: 600, fontSize: '13px', color: '#1e293b' }}>Superset Server URL:</label>
            <input
              className="filter-input"
              style={{ flex: '1 1 280px', maxWidth: '460px' }}
              value={draftUrl}
              onChange={(e) => setDraftUrl(e.target.value)}
              placeholder="http://localhost:8088"
            />
            <button type="submit" className="button button-primary">Áp dụng</button>
            <span style={{ fontSize: '12px', color: '#64748b' }}>
              Mặc định đọc từ <code>VITE_SUPERSET_URL</code> (khởi chạy cục bộ tại <code>nhom10-65httt/src/superset</code>).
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
              onClick={() => setActiveId(dash.id)}
              className="panel"
              style={{
                textAlign: 'left',
                cursor: 'pointer',
                border: isActive ? '2px solid #2563eb' : '1px solid #e2e8f0',
                background: isActive ? '#eff6ff' : '#ffffff',
                padding: '14px 16px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                <LayoutDashboard size={16} color={isActive ? '#2563eb' : '#64748b'} />
                <strong style={{ color: '#0f2447', fontSize: '14px' }}>{dash.title}</strong>
              </div>
              <div style={{ fontSize: '12.5px', color: '#475569', marginBottom: '6px' }}>{dash.subtitle}</div>
              <span style={{ fontSize: '11px', color: '#2563eb', fontWeight: 600 }}>{dash.badge}</span>
            </button>
          );
        })}
      </div>

      <section className="panel" style={{ padding: '12px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', flexWrap: 'wrap', gap: '8px' }}>
          <div>
            <h2 style={{ margin: 0, fontSize: '16px' }}>{active.title}</h2>
            <p style={{ margin: '2px 0 0', fontSize: '12px', color: '#64748b' }}>Nguồn nhúng: <code>{embedUrl}</code></p>
          </div>
          <span className="source-tag">Apache Superset 4.1</span>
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
    </>
  );
}
