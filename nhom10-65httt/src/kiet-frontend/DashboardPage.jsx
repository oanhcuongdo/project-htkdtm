import React, { useMemo, useState } from 'react';
import {
  INITIAL_ROOM_RECORDS,
  calculateHotelMetrics,
  groupByRoomType,
  formatVND,
} from './data/hotelMetricsData';
import FilterBar from './components/FilterBar';
import KpiCards from './components/KpiCards';
import PriceAndRevenueCharts from './components/PriceAndRevenueCharts';

const DEFAULT_FILTERS = {
  search: '',
  city: 'ALL',
  starRating: 'ALL',
  roomType: 'ALL',
};

export default function KietDashboardPage() {
  const [filters, setFilters] = useState(DEFAULT_FILTERS);

  const cities = useMemo(
    () => [...new Set(INITIAL_ROOM_RECORDS.map((r) => r.city))],
    []
  );
  const roomTypes = useMemo(
    () => [...new Set(INITIAL_ROOM_RECORDS.map((r) => r.roomType))],
    []
  );

  const filteredRecords = useMemo(() => {
    return INITIAL_ROOM_RECORDS.filter((item) => {
      const matchSearch = item.hotel
        .toLowerCase()
        .includes(filters.search.trim().toLowerCase());
      const matchCity = filters.city === 'ALL' || item.city === filters.city;
      const matchStar =
        filters.starRating === 'ALL' ||
        String(item.starRating) === filters.starRating;
      const matchRoomType =
        filters.roomType === 'ALL' || item.roomType === filters.roomType;

      return matchSearch && matchCity && matchStar && matchRoomType;
    });
  }, [filters]);

  const metrics = useMemo(
    () => calculateHotelMetrics(filteredRecords),
    [filteredRecords]
  );
  const roomTypeData = useMemo(
    () => groupByRoomType(filteredRecords),
    [filteredRecords]
  );

  const handleFilterChange = (key, value) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
  };

  const handleResetFilters = () => {
    setFilters(DEFAULT_FILTERS);
  };

  return (
    <div
      style={{
        padding: '24px',
        background: '#f8fafc',
        minHeight: '100vh',
        fontFamily: 'system-ui, -apple-system, sans-serif',
      }}
    >
      <div style={{ maxWidth: '1200px', margin: '0 auto' }}>
        <div style={{ marginBottom: '20px' }}>
          <h1 style={{ margin: '0 0 6px', fontSize: '24px', color: '#0f172a' }}>
            Dashboard Phân Tích Giá Phòng & Hiệu Quả Kinh Doanh Khách Sạn
          </h1>
          <p style={{ margin: 0, fontSize: '14px', color: '#475569' }}>
            Module trực quan hóa dữ liệu — Nhóm 10 (65HTTT) • Phụ trách: Nguyễn Tuấn Kiệt
          </p>
        </div>

        <FilterBar
          filters={filters}
          onChange={handleFilterChange}
          onReset={handleResetFilters}
          cities={cities}
          roomTypes={roomTypes}
        />

        <KpiCards metrics={metrics} />

        <PriceAndRevenueCharts roomTypeData={roomTypeData} />

        <div
          style={{
            background: '#ffffff',
            borderRadius: '12px',
            padding: '18px',
            border: '1px solid #e2e8f0',
            overflowX: 'auto',
          }}
        >
          <h3 style={{ margin: '0 0 12px', fontSize: '16px', color: '#0f172a' }}>
            Chi tiết giá phòng & hiệu suất ({filteredRecords.length} bản ghi)
          </h3>
          <table
            style={{
              width: '100%',
              borderCollapse: 'collapse',
              fontSize: '14px',
            }}
          >
            <thead>
              <tr style={{ borderBottom: '2px solid #e2e8f0', textAlign: 'left' }}>
                <th style={{ padding: '10px' }}>Khách sạn</th>
                <th style={{ padding: '10px' }}>Thành phố</th>
                <th style={{ padding: '10px' }}>Hạng sao</th>
                <th style={{ padding: '10px' }}>Loại phòng</th>
                <th style={{ padding: '10px' }}>Giá phòng</th>
                <th style={{ padding: '10px' }}>Đã bán / Quỹ</th>
              </tr>
            </thead>
            <tbody>
              {filteredRecords.map((row) => (
                <tr key={row.id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                  <td style={{ padding: '10px', fontWeight: 600 }}>{row.hotel}</td>
                  <td style={{ padding: '10px' }}>{row.city}</td>
                  <td style={{ padding: '10px' }}>{row.starRating} ★</td>
                  <td style={{ padding: '10px' }}>{row.roomType}</td>
                  <td style={{ padding: '10px' }}>{formatVND(row.price)}</td>
                  <td style={{ padding: '10px' }}>
                    {row.roomsSold}/{row.totalRooms} phòng
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}