/**
 * Tiện ích tổng hợp và đánh giá chỉ số KPI khách sạn (ADR, Occupancy, RevPAR)
 */
import { getDashboardPeriodRanges, isDateInRange } from './dashboardAnalytics.js';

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
    return kpiList.slice(0, 15);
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

export function calculateRevenueScenario({
  price = 0,
  roomsAvailable = 0,
  occupancy = 0,
  nights = 30,
  baselineRevenue = 0,
  baselineRevpar = 0,
} = {}) {
  const safePrice = Math.max(0, Number(price) || 0);
  const safeRooms = Math.max(0, Number(roomsAvailable) || 0);
  const safeOccupancy = Math.min(100, Math.max(0, Number(occupancy) || 0));
  const safeNights = Math.max(0, Number(nights) || 0);
  const soldRooms = safeRooms * safeOccupancy / 100 * safeNights;
  const revenue = Math.round(soldRooms * safePrice);
  const totalRoomNights = safeRooms * safeNights;
  const revpar = totalRoomNights > 0 ? Math.round(revenue / totalRoomNights) : 0;
  const revenueDeltaPercent = Number.isFinite(baselineRevenue) && baselineRevenue > 0
    ? Number((((revenue - baselineRevenue) / baselineRevenue) * 100).toFixed(1))
    : null;
  const revparDelta = Number.isFinite(baselineRevpar) && baselineRevpar > 0
    ? revpar - Math.round(baselineRevpar)
    : null;

  return {
    soldRooms: Math.round(soldRooms),
    revenue,
    revpar,
    revenueDeltaPercent,
    revparDelta,
  };
}

/**
 * Lọc bản ghi hiệu quả vận hành theo thành phố, hạng sao và khoảng thời gian.
 */
export function filterPerformanceRecords(
  records = [],
  hotels = [],
  { city = 'Tất cả', stars = 'Tất cả', period = 'Tất cả', now = new Date(), reportYear = 2026 } = {},
) {
  const starsByHotelId = new Map(hotels.map((hotel) => [hotel.id, hotel.stars || 0]));
  const range = period && period !== 'Tất cả'
    ? getDashboardPeriodRanges(period, now, reportYear).current
    : null;

  return records.filter((record) => {
    if (city !== 'Tất cả' && record.city !== city) return false;
    if (stars !== 'Tất cả') {
      const hotelStars = starsByHotelId.get(record.hotelId) ?? record.stars ?? 0;
      if (`${hotelStars} sao` !== stars) return false;
    }
    if (range && !isDateInRange(record.month, range)) return false;
    return true;
  });
}

/**
 * Tổng hợp so sánh giá và chỉ số cạnh tranh ngành khách sạn (MPI, ARI, RGI) cho nhóm đối thủ.
 */
export function buildCompetitorBenchmark(candidates = [], priceRecords = [], performanceRecords = []) {
  const kpiByHotel = new Map(calculateHotelKpis(performanceRecords).map((item) => [item.hotelId, item]));

  const rows = candidates.map((hotel) => {
    const observations = priceRecords.filter((record) => record.hotelId === hotel.id);
    const avgPrice = observations.length
      ? Math.round(observations.reduce((sum, record) => sum + Number(record.price || 0), 0) / observations.length)
      : null;
    const minPrice = observations.length ? Math.min(...observations.map((record) => Number(record.price || 0))) : null;
    const maxPrice = observations.length ? Math.max(...observations.map((record) => Number(record.price || 0))) : null;
    const kpi = kpiByHotel.get(hotel.id) || null;

    return {
      hotelId: hotel.id,
      hotel: hotel.name,
      city: hotel.city,
      stars: hotel.stars || 0,
      avgPrice,
      minPrice,
      maxPrice,
      snapshotCount: observations.length,
      adr: kpi?.adr ?? null,
      occupancy: kpi?.occupancy ?? null,
      revpar: kpi?.revpar ?? null,
      revenue: kpi?.revenue ?? null,
      roomsSold: kpi?.roomsSold ?? 0,
      roomsAvailable: kpi?.roomsAvailable ?? 0,
    };
  });

  const withPerf = rows.filter((row) => row.roomsAvailable > 0);
  const totalSold = withPerf.reduce((sum, row) => sum + row.roomsSold, 0);
  const totalAvailable = withPerf.reduce((sum, row) => sum + row.roomsAvailable, 0);
  const totalRevenue = withPerf.reduce((sum, row) => sum + (row.revenue || 0), 0);

  const compsetAdr = totalSold > 0 ? totalRevenue / totalSold : 0;
  const compsetOccupancy = totalAvailable > 0 ? (totalSold / totalAvailable) * 100 : 0;
  const compsetRevpar = totalAvailable > 0 ? totalRevenue / totalAvailable : 0;

  return {
    compset: {
      adr: Math.round(compsetAdr),
      occupancy: Number(compsetOccupancy.toFixed(1)),
      revpar: Math.round(compsetRevpar),
      hotelCount: withPerf.length,
    },
    rows: rows.map((row) => ({
      ...row,
      ari: row.adr !== null && compsetAdr > 0 ? Number(((row.adr / compsetAdr) * 100).toFixed(1)) : null,
      mpi: row.occupancy !== null && compsetOccupancy > 0 ? Number(((row.occupancy / compsetOccupancy) * 100).toFixed(1)) : null,
      rgi: row.revpar !== null && compsetRevpar > 0 ? Number(((row.revpar / compsetRevpar) * 100).toFixed(1)) : null,
    })),
  };
}

/**
 * Tính KPI vận hành của 1 khách sạn và đối chiếu với trung bình phân khúc cùng thành phố / hạng sao.
 */
export function buildHotelBenchmarkComparison(hotel, hotels = [], performanceRecords = []) {
  if (!hotel) return null;

  const hotelRecords = performanceRecords
    .filter((record) => record.hotelId === hotel.id)
    .sort((a, b) => String(a.month).localeCompare(String(b.month)));
  const monthly = hotelRecords.map((record) => {
    const roomsAvailable = Number(record.roomsAvailable || 0);
    const roomsSold = Number(record.roomsSold || 0);
    const revenue = Number(record.roomRevenue || 0);
    return {
      month: String(record.month).slice(0, 7),
      revenue,
      roomsSold,
      roomsAvailable,
      adr: roomsSold > 0 ? Math.round(revenue / roomsSold) : 0,
      occupancy: roomsAvailable > 0 ? Number(((roomsSold / roomsAvailable) * 100).toFixed(1)) : 0,
      revpar: roomsAvailable > 0 ? Math.round(revenue / roomsAvailable) : 0,
    };
  });

  const hotelKpi = calculateHotelKpis(hotelRecords)[0] || null;
  const peerIds = new Set(
    hotels
      .filter((item) =>
        item.id !== hotel.id &&
        item.city === hotel.city &&
        (!hotel.stars || !item.stars || item.stars === hotel.stars))
      .map((item) => item.id),
  );
  const peerKpis = calculateHotelKpis(performanceRecords.filter((record) => peerIds.has(record.hotelId)));

  const peerTotals = peerKpis.reduce(
    (acc, item) => ({
      revenue: acc.revenue + item.revenue,
      roomsSold: acc.roomsSold + item.roomsSold,
      roomsAvailable: acc.roomsAvailable + item.roomsAvailable,
    }),
    { revenue: 0, roomsSold: 0, roomsAvailable: 0 },
  );
  const segmentAdr = peerTotals.roomsSold > 0 ? Math.round(peerTotals.revenue / peerTotals.roomsSold) : 0;
  const segmentOccupancy = peerTotals.roomsAvailable > 0
    ? Number(((peerTotals.roomsSold / peerTotals.roomsAvailable) * 100).toFixed(1))
    : 0;
  const segmentRevpar = peerTotals.roomsAvailable > 0 ? Math.round(peerTotals.revenue / peerTotals.roomsAvailable) : 0;

  return {
    kpi: hotelKpi,
    monthly,
    peerCount: peerKpis.length,
    segmentAvg: peerKpis.length ? { adr: segmentAdr, occupancy: segmentOccupancy, revpar: segmentRevpar } : null,
    ari: hotelKpi && segmentAdr > 0 ? Number(((hotelKpi.adr / segmentAdr) * 100).toFixed(1)) : null,
    mpi: hotelKpi && segmentOccupancy > 0 ? Number(((hotelKpi.occupancy / segmentOccupancy) * 100).toFixed(1)) : null,
    rgi: hotelKpi && segmentRevpar > 0 ? Number(((hotelKpi.revpar / segmentRevpar) * 100).toFixed(1)) : null,
  };
}