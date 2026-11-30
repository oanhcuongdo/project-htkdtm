import React from 'react';
import { Search, RotateCcw } from 'lucide-react';

export default function FilterBar({
  filters,
  onChange,
  onReset,
  cities,
  roomTypes,
}) {
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
        gap: '12px',
        padding: '16px',
        background: '#ffffff',
        borderRadius: '12px',
        border: '1px solid #e2e8f0',
        marginBottom: '20px',
      }}
    >
      <div style={{ position: 'relative' }}>
        <Search
          size={16}
          style={{
            position: 'absolute',
            left: '10px',
            top: '50%',
            transform: 'translateY(-50%)',
            color: '#64748b',
          }}
        />
        <input
          type="text"
          placeholder="Tìm tên khách sạn..."
          value={filters.search}
          onChange={(e) => onChange('search', e.target.value)}
          style={{
            width: '100%',
            padding: '8px 10px 8px 34px',
            borderRadius: '8px',
            border: '1px solid #cbd5e1',
            fontSize: '14px',
            boxSizing: 'border-box',
          }}
        />
      </div>

      <select
        value={filters.city}
        onChange={(e) => onChange('city', e.target.value)}
        style={{
          padding: '8px 10px',
          borderRadius: '8px',
          border: '1px solid #cbd5e1',
          fontSize: '14px',
          background: '#fff',
        }}
      >
        <option value="ALL">Tất cả thành phố</option>
        {cities.map((city) => (
          <option key={city} value={city}>
            {city}
          </option>
        ))}
      </select>

      <select
        value={filters.starRating}
        onChange={(e) => onChange('starRating', e.target.value)}
        style={{
          padding: '8px 10px',
          borderRadius: '8px',
          border: '1px solid #cbd5e1',
          fontSize: '14px',
          background: '#fff',
        }}
      >
        <option value="ALL">Tất cả hạng sao</option>
        <option value="5">5 sao</option>
        <option value="4">4 sao</option>
        <option value="3">3 sao</option>
      </select>

      <select
        value={filters.roomType}
        onChange={(e) => onChange('roomType', e.target.value)}
        style={{
          padding: '8px 10px',
          borderRadius: '8px',
          border: '1px solid #cbd5e1',
          fontSize: '14px',
          background: '#fff',
        }}
      >
        <option value="ALL">Tất cả loại phòng</option>
        {roomTypes.map((type) => (
          <option key={type} value={type}>
            {type}
          </option>
        ))}
      </select>

      <button
        type="button"
        onClick={onReset}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '6px',
          padding: '8px 12px',
          borderRadius: '8px',
          border: '1px solid #cbd5e1',
          background: '#f8fafc',
          color: '#0f172a',
          fontWeight: 600,
          fontSize: '14px',
          cursor: 'pointer',
        }}
      >
        <RotateCcw size={15} />
        Đặt lại bộ lọc
      </button>
    </div>
  );
}