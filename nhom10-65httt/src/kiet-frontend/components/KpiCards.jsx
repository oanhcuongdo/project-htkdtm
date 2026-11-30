import React from 'react';
import { BedDouble, TrendingUp, Percent, Coins } from 'lucide-react';
import { formatVND } from '../data/hotelMetricsData';

export default function KpiCards({ metrics }) {
  const cards = [
    {
      title: 'Giá phòng trung bình',
      value: formatVND(metrics.avgPrice),
      subtitle: 'Trung bình niêm yết theo bản ghi lọc',
      icon: BedDouble,
      accent: '#2563eb',
    },
    {
      title: 'ADR (Giá phòng bình quân/đêm)',
      value: formatVND(metrics.adr),
      subtitle: 'Doanh thu phòng / Số phòng đã bán',
      icon: Coins,
      accent: '#059669',
    },
    {
      title: 'Công suất phòng (Occupancy)',
      value: `${metrics.occupancyRate}%`,
      subtitle: 'Tỷ lệ lấp đầy trên tổng quỹ phòng',
      icon: Percent,
      accent: '#d97706',
    },
    {
      title: 'RevPAR (Doanh thu / Phòng khả dụng)',
      value: formatVND(metrics.revpar),
      subtitle: 'Chỉ số hiệu quả kinh doanh cốt lõi',
      icon: TrendingUp,
      accent: '#7c3aed',
    },
  ];

  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
        gap: '16px',
        marginBottom: '20px',
      }}
    >
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <div
            key={card.title}
            style={{
              background: '#ffffff',
              borderRadius: '12px',
              padding: '18px',
              border: '1px solid #e2e8f0',
              borderTop: `4px solid ${card.accent}`,
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                marginBottom: '10px',
              }}
            >
              <span
                style={{
                  fontSize: '13px',
                  fontWeight: 600,
                  color: '#475569',
                }}
              >
                {card.title}
              </span>
              <Icon size={18} color={card.accent} />
            </div>
            <div
              style={{
                fontSize: '22px',
                fontWeight: 700,
                color: '#0f172a',
                marginBottom: '6px',
              }}
            >
              {card.value}
            </div>
            <div style={{ fontSize: '12px', color: '#64748b' }}>
              {card.subtitle}
            </div>
          </div>
        );
      })}
    </div>
  );
}