import React from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';

export default function PriceAndRevenueCharts({ roomTypeData }) {
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))',
        gap: '16px',
        marginBottom: '20px',
      }}
    >
      <div
        style={{
          background: '#ffffff',
          borderRadius: '12px',
          padding: '18px',
          border: '1px solid #e2e8f0',
        }}
      >
        <h3 style={{ margin: '0 0 12px', fontSize: '16px', color: '#0f172a' }}>
          Giá phòng trung bình theo loại phòng (VNĐ)
        </h3>
        <div style={{ width: '100%', height: 280 }}>
          <ResponsiveContainer>
            <BarChart data={roomTypeData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="roomType" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip
                formatter={(val) =>
                  `${Number(val).toLocaleString('vi-VN')} VNĐ`
                }
              />
              <Legend />
              <Bar
                dataKey="avgPrice"
                name="Giá trung bình (VNĐ)"
                fill="#2563eb"
                radius={[6, 6, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div
        style={{
          background: '#ffffff',
          borderRadius: '12px',
          padding: '18px',
          border: '1px solid #e2e8f0',
        }}
      >
        <h3 style={{ margin: '0 0 12px', fontSize: '16px', color: '#0f172a' }}>
          Doanh thu ước tính theo loại phòng (Triệu VNĐ)
        </h3>
        <div style={{ width: '100%', height: 280 }}>
          <ResponsiveContainer>
            <BarChart data={roomTypeData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="roomType" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip formatter={(val) => `${val} triệu VNĐ`} />
              <Legend />
              <Bar
                dataKey="revenueMillion"
                name="Doanh thu (Triệu VNĐ)"
                fill="#059669"
                radius={[6, 6, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}