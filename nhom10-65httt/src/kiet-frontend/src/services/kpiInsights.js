/**
 * Tiện ích tổng hợp và đánh giá chỉ số KPI khách sạn (ADR, Occupancy, RevPAR)
 */

export function calculateHotelKpis(performanceRecords = []) {
  const byHotel = new Map();

  performanceRecords.forEach((record) => {
    const key = record.hotelId;
    const current = byHotel.get(key) || {
      hotelId: record.hotelId,
      hotel: record.hotel,
      city: record.city,
      revenue: 0,
      roomsSold: 0,
      roomsAvailable: 0,
      monthsTracked: 0,
    };

    current.revenue += Number(record.roomRevenue || 0);
    current.roomsSold += Number(record.roomsSold || 0);
    current.roomsAvailable += Number(record.roomsAvailable || 0);
    current.monthsTracked += 1;

    byHotel.set(key, current);
  });

  return [...byHotel.values()]
    .map((item) => {
      const adr = item.roomsSold > 0 ? Math.round(item.revenue / item.roomsSold) : 0;
      const occupancy = item.roomsAvailable > 0
        ? Number(((item.roomsSold / item.roomsAvailable) * 100).toFixed(1))
        : 0;
      const revpar = item.roomsAvailable > 0 ? Math.round(item.revenue / item.roomsAvailable) : 0;

      return {
        ...item,
        adr,
        occupancy,
        revpar,
        tier: occupancy >= 75 ? 'Hiệu suất cao' : occupancy >= 50 ? 'Ổn định' : 'Cần tối ưu',
      };
    })
    .sort((a, b) => b.revpar - a.revpar);
}

export function buildAiBenchmarkSummary(hotels = [], priceRecords = [], performanceRecords = []) {
  const kpiList = calculateHotelKpis(performanceRecords);
  if (kpiList.length > 0) {
    return kpiList;
  }

  return hotels.slice(0, 15).map((hotel) => {
    const records = priceRecords.filter((item) => item.hotelId === hotel.id);
    const avgPrice = records.length
      ? Math.round(records.reduce((sum, item) => sum + item.price, 0) / records.length)
      : 0;

    return {
      hotel: hotel.name,
      city: hotel.city,
      adr: avgPrice,
      occupancy: 0,
      revpar: 0,
      revenue: 0,
    };
  });
}

export function buildSmartInsights(hotels = [], priceRecords = [], performanceRecords = []) {
  const kpis = calculateHotelKpis(performanceRecords);
  const kpiByHotel = new Map(kpis.map((item) => [item.hotelId, item]));

  return hotels.map((hotel) => {
    const hotelPrices = priceRecords.filter((item) => item.hotelId === hotel.id);
    const avgPrice = hotelPrices.length
      ? Math.round(hotelPrices.reduce((sum, item) => sum + Number(item.price || 0), 0) / hotelPrices.length)
      : 0;

    const segmentPrices = priceRecords.filter((item) =>
      item.city === hotel.city &&
      (!hotel.stars || !item.stars || item.stars === hotel.stars));
    const segmentAvg = segmentPrices.length
      ? Math.round(segmentPrices.reduce((sum, item) => sum + Number(item.price || 0), 0) / segmentPrices.length)
      : avgPrice;
    const kpi = kpiByHotel.get(hotel.id);
    const occupancy = kpi?.occupancy || 0;

    let type = 'observe';
    let title = 'Theo dõi biến động';
    let description = 'Chưa đủ dữ liệu vận hành để đề xuất điều chỉnh.';
    let percent = 0;

    if (occupancy >= 75 && avgPrice > 0 && avgPrice < segmentAvg * 1.05) {
      type = 'growth';
      title = 'Cơ hội tăng giá';
      percent = 5;
      description = `Công suất ${occupancy.toFixed(1)}% cao hơn ngưỡng; thử tăng mức giá khoảng 5% rồi theo dõi RevPAR.`;
    } else if (occupancy > 0 && occupancy < 50) {
      type = 'warning';
      title = 'Nguy cơ công suất';
      percent = -7;
      description = `Công suất ${occupancy.toFixed(1)}% thấp; cân nhắc khuyến mãi có kiểm soát hoặc điều chỉnh mức giá xuống 7%.`;
    } else if (avgPrice > 0 && avgPrice > segmentAvg * 1.15) {
      type = 'risk';
      title = 'Giá cao hơn thị trường';
      percent = -5;
      description = `Giá trung bình cao hơn mức cùng phân khúc khoảng ${Math.round((avgPrice / segmentAvg - 1) * 100)}%.`;
    } else if (kpi) {
      type = 'stable';
      title = 'Hiệu suất ổn định';
      description = `RevPAR ${kpi.revpar.toLocaleString('vi-VN')} ₫ và công suất ${occupancy.toFixed(1)}% đang ở vùng cần duy trì.`;
    }

    const targetPrice = avgPrice > 0 ? Math.round(avgPrice * (1 + percent / 100)) : 0;
    return {
      hotelId: hotel.id,
      hotel: hotel.name,
      city: hotel.city,
      stars: hotel.stars,
      type,
      title,
      description,
      avgPrice,
      segmentAvg,
      occupancy,
      revpar: kpi?.revpar || 0,
      targetPrice,
      confidence: Math.min(95, 45 + hotelPrices.length * 5),
    };
  }).filter((item) => item.avgPrice > 0 || item.revpar > 0);
}

export function calculateRevenueScenario({ price = 0, roomsAvailable = 0, occupancy = 0, nights = 30 } = {}) {
  const safePrice = Math.max(0, Number(price) || 0);
  const safeRooms = Math.max(0, Number(roomsAvailable) || 0);
  const safeOccupancy = Math.min(100, Math.max(0, Number(occupancy) || 0));
  const safeNights = Math.max(0, Number(nights) || 0);
  const soldRooms = safeRooms * safeOccupancy / 100 * safeNights;

  return {
    soldRooms: Math.round(soldRooms),
    revenue: Math.round(soldRooms * safePrice),
  };
}