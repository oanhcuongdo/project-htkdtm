/**
 * Các hàm tính toán chỉ số KPI, lọc dữ liệu và xử lý nhập/xuất CSV cho Hotel BI.
 */

export const money = (value) => new Intl.NumberFormat('vi-VN').format(value || 0);

export const compactMoney = (value) => `${((value || 0) / 1000000).toFixed(1)} tr`;

export const revenueLabel = (value) => `${(value || 0).toFixed(1)} tỷ`;

/**
 * Average Daily Rate (ADR) = Doanh thu phòng / Số phòng đã bán.
 */
export function calculateAdr(roomRevenue, roomsSold) {
  if (!Number.isFinite(roomRevenue) || !Number.isFinite(roomsSold) || roomsSold <= 0) {
    return 0;
  }
  return Math.round(roomRevenue / roomsSold);
}

/**
 * Tỷ lệ lấp đầy (%) = (Số phòng đã bán / Tổng số phòng sẵn có) * 100.
 */
export function calculateOccupancy(roomsSold, availableRooms) {
  if (!Number.isFinite(roomsSold) || !Number.isFinite(availableRooms) || availableRooms <= 0 || roomsSold < 0) {
    return 0;
  }
  const pct = (roomsSold / availableRooms) * 100;
  return Math.min(100, Math.round(pct * 10) / 10);
}

/**
 * Revenue Per Available Room (RevPAR) = Doanh thu phòng / Tổng số phòng sẵn có.
 */
export function calculateRevpar(roomRevenue, availableRooms) {
  if (!Number.isFinite(roomRevenue) || !Number.isFinite(availableRooms) || availableRooms <= 0) {
    return 0;
  }
  return Math.round(roomRevenue / availableRooms);
}

/**
 * Tính RevPAR từ ADR và công suất (%): RevPAR = ADR * Occupancy / 100.
 */
export function calculateRevparFromAdr(adr, occupancyPercent) {
  if (!Number.isFinite(adr) || !Number.isFinite(occupancyPercent)) {
    return 0;
  }
  return Math.round((adr * occupancyPercent) / 100);
}

/**
 * Tốc độ tăng trưởng doanh thu (%) so với kỳ gốc.
 */
export function calculateRevenueGrowth(startRevenue, endRevenue) {
  if (!Number.isFinite(startRevenue) || !Number.isFinite(endRevenue) || startRevenue <= 0) {
    return 0;
  }
  return (endRevenue / startRevenue - 1) * 100;
}

/**
 * Tổng hợp các chỉ số KPI hiển thị trên Dashboard theo khoảng thời gian.
 */
export function getDashboardSummary(monthlyMetrics, priceRecords, hotels, period = '12 tháng qua') {
  const count = period === '3 tháng qua' ? 3 : period === '6 tháng qua' ? 6 : 12;
  const chartData = monthlyMetrics.slice(-count);
  const pricesForPeriod = priceRecords.filter((item) => item.monthIndex >= 12 - count);

  const avgPrice = pricesForPeriod.length
    ? Math.round(pricesForPeriod.reduce((sum, item) => sum + item.price, 0) / pricesForPeriod.length)
    : 0;
  const totalRevenue = chartData.reduce((sum, item) => sum + item.revenue, 0);
  const avgOccupancy = chartData.length
    ? Math.round(chartData.reduce((sum, item) => sum + item.occupancy, 0) / chartData.length)
    : 0;
  const avgRevpar = chartData.length
    ? Math.round(chartData.reduce((sum, item) => sum + item.revpar, 0) / chartData.length)
    : 0;

  const segmentColors = ['#3569e8', '#6ca6f5', '#b7d3fa', '#dce7fa'];
  const segmentData = hotels.length
    ? [5, 4, 3, 2]
        .map((stars, index) => ({
          name: `${stars} sao`,
          value: Math.round((hotels.filter((hotel) => hotel.stars === stars).length / hotels.length) * 100),
          color: segmentColors[index],
        }))
        .filter((segment) => segment.value > 0)
    : [];

  const topHotels = [...hotels]
    .sort((a, b) => b.base - a.base)
    .slice(0, 10)
    .map((hotel) => ({
      hotel: hotel.name.split(' ').slice(0, 2).join(' '),
      price: Math.round(hotel.base / 10000) / 100,
    }));

  return {
    count,
    chartData,
    avgPrice,
    totalRevenue,
    avgOccupancy,
    avgRevpar,
    segmentData,
    topHotels,
  };
}

/**
 * Lọc danh sách bản ghi giá phòng theo khu vực, hạng sao, loại phòng, tháng, khoảng giá và từ khóa.
 */
export function filterPriceRecords(
  records,
  { city = 'Tất cả', stars = 'Tất cả', room = 'Tất cả', month = 'Tất cả', minPrice = '', maxPrice = '', search = '' } = {},
) {
  const keyword = search.toLowerCase();
  return records.filter(
    (row) =>
      (city === 'Tất cả' || row.city === city) &&
      (stars === 'Tất cả' || `${row.stars} sao` === stars) &&
      (room === 'Tất cả' || row.roomType === room) &&
      (month === 'Tất cả' || row.month === month) &&
      (minPrice === '' || row.price >= Number(minPrice)) &&
      (maxPrice === '' || row.price <= Number(maxPrice)) &&
      row.hotel.toLowerCase().includes(keyword),
  );
}

/**
 * Xếp hạng khách sạn theo RevPAR giảm dần.
 */
export function rankHotelsByRevpar(metrics, limit = 10) {
  return [...metrics].sort((a, b) => b.revpar - a.revpar).slice(0, limit);
}

/**
 * Phân tích và chuẩn hóa các dòng dữ liệu nhập từ tệp CSV/Excel.
 */
export function parseImportedPriceRows(rows, hotels, months, sourceName = 'import.csv') {
  if (!Array.isArray(rows) || !rows.length) {
    throw new Error('Tệp không có dữ liệu.');
  }

  const headers = rows[0].map((cell) => String(cell ?? '').trim().toLowerCase());
  const columnIndex = (names) => headers.findIndex((header) => names.some((name) => header.includes(name)));

  const hotelColumn = columnIndex(['hotel', 'khách sạn', 'khach san']);
  const roomColumn = columnIndex(['roomtype', 'room type', 'loại phòng', 'loai phong']);
  const priceColumn = columnIndex(['price', 'giá', 'gia']);
  const dateColumn = columnIndex(['date', 'ngày', 'ngay']);

  if (hotelColumn < 0 || roomColumn < 0 || priceColumn < 0) {
    throw new Error('Thiếu cột bắt buộc. Cần có: hotel, roomType, price; date là tùy chọn.');
  }

  const timestamp = Date.now();
  const imported = rows
    .slice(1)
    .map((cells, index) => {
      const hotelName = String(cells[hotelColumn] ?? '').trim();
      const roomType = String(cells[roomColumn] ?? '').trim();
      const rawPrice = cells[priceColumn];
      const rawDate = dateColumn < 0 ? '' : cells[dateColumn];
      const date =
        rawDate instanceof Date
          ? rawDate.toISOString().slice(0, 10)
          : String(rawDate || '2025-01-15').trim();
      const hotel = hotels.find((item) => item.name.toLowerCase() === hotelName.toLowerCase());
      const price =
        typeof rawPrice === 'number'
          ? rawPrice
          : Number(String(rawPrice ?? '').replace(/[^\d-]/g, ''));
      if (!hotel || !Number.isFinite(price) || price <= 0) return null;
      const monthIndex = Math.max(0, Number(date.match(/^\d{4}-(\d{2})/)?.[1] || 1) - 1);
      return {
        id: `import-${timestamp}-${index}`,
        hotelId: hotel.id,
        hotel: hotel.name,
        city: hotel.city,
        area: hotel.area,
        stars: hotel.stars,
        roomType: roomType || 'Deluxe',
        price,
        date,
        source: sourceName,
        month: months[monthIndex] || 'T.01',
        monthIndex,
      };
    })
    .filter(Boolean);

  if (!imported.length) {
    throw new Error('Không có dòng hợp lệ. Tên khách sạn phải trùng với danh mục demo và giá phải lớn hơn 0.');
  }

  return imported;
}

/**
 * Tạo chuỗi CSV kèm UTF-8 BOM để tương thích tốt với Microsoft Excel.
 */
export function buildCsvContent(rows) {
  if (!Array.isArray(rows) || !rows.length) return '';
  const keys = Object.keys(rows[0]);
  const csv = [
    keys.join(','),
    ...rows.map((row) =>
      keys.map((key) => `"${String(row[key] ?? '').replaceAll('"', '""')}"`).join(','),
    ),
  ].join('\r\n');
  return `\ufeff${csv}`;
}
