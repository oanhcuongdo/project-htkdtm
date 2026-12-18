/**
 * Module Tối ưu hóa Doanh thu & Chấm điểm Sức khỏe BI (Prescriptive & Strategic BI):
 * 1. Mô hình Tối ưu hóa Giá phòng Động theo độ co giãn cầu (Price Elasticity Curve)
 * 2. Phân tích Đa kịch bản Rủi ro (Stress-Testing: Bi quan / Cơ sở / Tối ưu / Lạc quan)
 * 3. Chấm điểm Sức khỏe Kinh doanh Khách sạn (Hotel BI Health Score 0-100, Hạng S/A/B/C)
 */
import { calculateHotelKpis } from './kpiInsights.js';

/**
 * Xây dựng đường cong tối ưu hóa giá theo độ co giãn cầu (Price Elasticity of Demand).
 * Công thức: O(P) = clamp(O0 * (1 + elasticity * (P - P0) / P0), 0, 100)
 */
export function buildElasticityCurve({
  baseAdr = 0,
  baseOccupancy = 0,
  roomsAvailable = 0,
  elasticity = -1.2,
  nights = 30,
} = {}) {
  const safeAdr = Math.max(0, Number(baseAdr) || 0);
  const safeOcc = Math.min(100, Math.max(0, Number(baseOccupancy) || 0));
  const safeRooms = Math.max(0, Number(roomsAvailable) || 0);
  const safeElasticity = Math.min(-0.1, Math.max(-3.5, Number(elasticity) || -1.2));
  const safeNights = Math.max(1, Number(nights) || 30);

  if (safeAdr <= 0 || safeOcc <= 0) {
    return {
      ready: false,
      points: [],
      baseline: null,
      optimal: null,
      revparUpliftPercent: 0,
      monthlyRevenueGain: 0,
    };
  }

  const points = [];
  for (let deltaPct = -30; deltaPct <= 30; deltaPct += 2) {
    const price = Math.round(safeAdr * (1 + deltaPct / 100));
    const occRaw = safeOcc * (1 + safeElasticity * (deltaPct / 100));
    const occupancy = Number(Math.min(100, Math.max(0, occRaw)).toFixed(1));
    const revpar = Math.round(price * (occupancy / 100));
    const revenue30d = Math.round(revpar * safeRooms * safeNights);

    points.push({
      deltaPct,
      label: `${deltaPct > 0 ? '+' : ''}${deltaPct}%`,
      price,
      occupancy,
      revpar,
      revenue30d,
    });
  }

  const baseline = points.find((item) => item.deltaPct === 0) || points[0];
  const optimal = points.reduce(
    (best, item) => (item.revpar > best.revpar ? item : best),
    baseline,
  );
  const revparUpliftPercent = baseline.revpar > 0
    ? Number((((optimal.revpar - baseline.revpar) / baseline.revpar) * 100).toFixed(1))
    : 0;
  const monthlyRevenueGain = optimal.revenue30d - baseline.revenue30d;

  return {
    ready: true,
    points,
    baseline,
    optimal,
    revparUpliftPercent,
    monthlyRevenueGain,
  };
}

/**
 * So sánh 4 kịch bản chiến lược (Bi quan, Cơ sở, Tối ưu giá động, Lạc quan).
 */
export function buildStressTestScenarios({
  baseAdr = 0,
  baseOccupancy = 0,
  roomsAvailable = 0,
  elasticity = -1.2,
  nights = 30,
} = {}) {
  const curve = buildElasticityCurve({ baseAdr, baseOccupancy, roomsAvailable, elasticity, nights });
  if (!curve.ready) return [];

  const safeRooms = Math.max(0, Number(roomsAvailable) || 0);
  const safeNights = Math.max(1, Number(nights) || 30);
  const baseRev30 = curve.baseline.revenue30d;

  const makeScenario = (id, name, tone, adr, occ) => {
    const clampedOcc = Number(Math.min(100, Math.max(0, occ)).toFixed(1));
    const safePrice = Math.max(0, Math.round(adr));
    const revpar = Math.round(safePrice * (clampedOcc / 100));
    const revenue30d = Math.round(revpar * safeRooms * safeNights);
    const deltaPercent = baseRev30 > 0
      ? Number((((revenue30d - baseRev30) / baseRev30) * 100).toFixed(1))
      : 0;
    return {
      id,
      name,
      tone,
      adr: safePrice,
      occupancy: clampedOcc,
      revpar,
      revenue30d,
      revenueAnnual: revenue30d * 12,
      deltaPercent,
    };
  };

  return [
    makeScenario('pessimistic', 'Bi quan (Suy giảm cầu)', 'warning', baseAdr * 0.95, baseOccupancy - 12),
    makeScenario('baseline', 'Cơ sở (Hiện tại)', 'neutral', curve.baseline.price, curve.baseline.occupancy),
    makeScenario('optimal', 'Tối ưu giá động (P*)', 'positive', curve.optimal.price, curve.optimal.occupancy),
    makeScenario('optimistic', 'Lạc quan (Cao điểm)', 'info', baseAdr * 1.08, baseOccupancy + 10),
  ];
}

/**
 * Chấm điểm Sức khỏe Kinh doanh Khách sạn (Hotel BI Health Score 0–100) trên 4 trụ cột:
 * - Hiệu suất RevPAR (35 điểm)
 * - Sức khỏe Công suất (25 điểm)
 * - Động lực tăng trưởng doanh thu nửa sau vs nửa đầu kỳ (20 điểm)
 * - Kỷ luật định giá & không có bất thường giá (20 điểm)
 */
export function buildHotelHealthScores({
  hotels = [],
  priceRecords = [],
  performanceRecords = [],
  anomalies = [],
} = {}) {
  const kpis = calculateHotelKpis(performanceRecords);
  if (!kpis.length) return [];

  const maxRevpar = Math.max(1, ...kpis.map((item) => item.revpar));
  const hotelMap = new Map(hotels.map((hotel) => [hotel.id, hotel]));
  const anomalyCountByHotel = new Map();
  anomalies.forEach((item) => {
    anomalyCountByHotel.set(item.hotelId, (anomalyCountByHotel.get(item.hotelId) || 0) + 1);
  });

  // Tính momentum (nửa sau vs nửa đầu) cho từng khách sạn
  const perfByHotel = new Map();
  performanceRecords.forEach((record) => {
    const list = perfByHotel.get(record.hotelId) || [];
    list.push(record);
    perfByHotel.set(record.hotelId, list);
  });

  // Đếm snapshot theo khách sạn
  const priceCountByHotel = new Map();
  priceRecords.forEach((record) => {
    priceCountByHotel.set(record.hotelId, (priceCountByHotel.get(record.hotelId) || 0) + 1);
  });

  return kpis
    .map((kpi) => {
      const hotelInfo = hotelMap.get(kpi.hotelId) || {};
      const revparScore = Math.round((kpi.revpar / maxRevpar) * 35);
      const occupancyScore = Math.round(Math.min(1, kpi.occupancy / 80) * 25);

      const records = [...(perfByHotel.get(kpi.hotelId) || [])]
        .sort((a, b) => String(a.month).localeCompare(String(b.month)));
      let growthPercent = 0;
      let momentumScore = 12;
      if (records.length >= 2) {
        const mid = Math.floor(records.length / 2);
        const firstHalf = records.slice(0, mid).reduce((sum, r) => sum + Number(r.roomRevenue || 0), 0);
        const secondHalf = records.slice(mid).reduce((sum, r) => sum + Number(r.roomRevenue || 0), 0);
        if (firstHalf > 0) {
          growthPercent = Number((((secondHalf - firstHalf) / firstHalf) * 100).toFixed(1));
          // Map [-20%, +20%] -> [0, 20]
          momentumScore = Math.round(Math.min(20, Math.max(0, 10 + (growthPercent / 2))));
        }
      }

      const anomalyCount = anomalyCountByHotel.get(kpi.hotelId) || 0;
      const snapshotCount = priceCountByHotel.get(kpi.hotelId) || 0;
      const pricingScore = snapshotCount === 0
        ? 10
        : Math.max(0, 20 - anomalyCount * 8);

      const totalScore = Math.min(100, revparScore + occupancyScore + momentumScore + pricingScore);
      const grade = totalScore >= 80 ? 'S' : totalScore >= 65 ? 'A' : totalScore >= 50 ? 'B' : 'C';

      return {
        hotelId: kpi.hotelId,
        hotel: kpi.hotel,
        city: kpi.city,
        stars: hotelInfo.stars || 0,
        adr: kpi.adr,
        occupancy: kpi.occupancy,
        revpar: kpi.revpar,
        revenue: kpi.revenue,
        growthPercent,
        anomalyCount,
        revparScore,
        occupancyScore,
        momentumScore,
        pricingScore,
        totalScore,
        grade,
      };
    })
    .sort((a, b) => b.totalScore - a.totalScore);
}
