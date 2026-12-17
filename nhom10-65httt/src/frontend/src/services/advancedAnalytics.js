/**
 * Module phân tích BI nâng cao:
 * - Dự báo chuỗi thời gian bằng hồi quy tuyến tính (Predictive Analytics)
 * - Phân tích tính mùa vụ & Ma trận nhiệt Khu vực × Tháng (Seasonality & Heatmap)
 * - Phân tích Pareto 80/20 - Phân loại ABC doanh thu
 * - Thống kê phân phối giá (Min, Q1, Median, Q3, Max, Độ lệch chuẩn, Hệ số biến thiên CV%)
 * - Tóm tắt điều hành tự động (Automated Executive Narrative)
 */

function quantile(sorted, q) {
  if (!sorted.length) return 0;
  const pos = (sorted.length - 1) * q;
  const base = Math.floor(pos);
  const rest = pos - base;
  if (sorted[base + 1] !== undefined) {
    return sorted[base] + rest * (sorted[base + 1] - sorted[base]);
  }
  return sorted[base];
}

function addMonths(ym, offset) {
  const [yearStr, monthStr] = String(ym).split('-');
  const year = Number(yearStr);
  const month = Number(monthStr);
  if (!Number.isFinite(year) || !Number.isFinite(month)) return `+${offset}T`;
  const date = new Date(year, month - 1 + offset, 1);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
}

function linearRegression(values) {
  const n = values.length;
  if (n < 2) return { slope: 0, intercept: values[0] || 0, rSquared: 0, stdError: 0 };

  let sumX = 0;
  let sumY = 0;
  let sumXY = 0;
  let sumXX = 0;
  for (let i = 0; i < n; i += 1) {
    sumX += i;
    sumY += values[i];
    sumXY += i * values[i];
    sumXX += i * i;
  }

  const denom = n * sumXX - sumX * sumX;
  const slope = denom !== 0 ? (n * sumXY - sumX * sumY) / denom : 0;
  const intercept = (sumY - slope * sumX) / n;

  const meanY = sumY / n;
  let ssTot = 0;
  let ssRes = 0;
  for (let i = 0; i < n; i += 1) {
    const predicted = intercept + slope * i;
    ssTot += (values[i] - meanY) ** 2;
    ssRes += (values[i] - predicted) ** 2;
  }

  const rSquared = ssTot > 0 ? Math.max(0, Math.min(1, 1 - ssRes / ssTot)) : 0;
  const stdError = n > 2 ? Math.sqrt(ssRes / (n - 2)) : 0;
  return { slope, intercept, rSquared, stdError };
}

/**
 * Dự báo doanh thu, công suất và RevPAR cho `horizon` tháng tiếp theo bằng hồi quy tuyến tính.
 */
export function buildPerformanceForecast(monthlySummary = [], horizon = 3) {
  const clean = [...monthlySummary]
    .filter((item) => item.month && Number.isFinite(item.revenue))
    .sort((a, b) => String(a.month).localeCompare(String(b.month)));

  if (clean.length < 3) {
    return {
      ready: false,
      series: [],
      forecastPoints: [],
      trend: 'flat',
      monthlySlope: 0,
      rSquared: 0,
      projectedTotalRevenue: 0,
      projectedAvgOccupancy: 0,
      projectedAvgRevpar: 0,
    };
  }

  const revenues = clean.map((item) => Number(item.revenue || 0));
  const occupancies = clean.map((item) => Number(item.occupancy || 0));
  const revpars = clean.map((item) => Number(item.revpar || 0));

  const revReg = linearRegression(revenues);
  const occReg = linearRegression(occupancies);
  const revparReg = linearRegression(revpars);

  const lastMonth = clean[clean.length - 1].month;
  const historicalSeries = clean.map((item, index) => ({
    month: item.month,
    isForecast: false,
    actualRevenue: Math.round(item.revenue),
    forecastRevenue: index === clean.length - 1 ? Math.round(item.revenue) : null,
    actualOccupancy: Number(item.occupancy.toFixed(1)),
    forecastOccupancy: index === clean.length - 1 ? Number(item.occupancy.toFixed(1)) : null,
    actualRevpar: Math.round(item.revpar),
    forecastRevpar: index === clean.length - 1 ? Math.round(item.revpar) : null,
  }));

  const forecastPoints = [];
  for (let step = 1; step <= horizon; step += 1) {
    const x = clean.length - 1 + step;
    const predictedRev = Math.max(0, Math.round(revReg.intercept + revReg.slope * x));
    const margin = Math.round(revReg.stdError * 1.28);
    const predictedOcc = Number(Math.max(0, Math.min(100, occReg.intercept + occReg.slope * x)).toFixed(1));
    const predictedRevpar = Math.max(0, Math.round(revparReg.intercept + revparReg.slope * x));

    forecastPoints.push({
      month: addMonths(lastMonth, step),
      isForecast: true,
      actualRevenue: null,
      forecastRevenue: predictedRev,
      revenueLow: Math.max(0, predictedRev - margin),
      revenueHigh: predictedRev + margin,
      actualOccupancy: null,
      forecastOccupancy: predictedOcc,
      actualRevpar: null,
      forecastRevpar: predictedRevpar,
    });
  }

  const avgRevenue = revenues.reduce((sum, val) => sum + val, 0) / revenues.length;
  const relativeSlope = avgRevenue > 0 ? revReg.slope / avgRevenue : 0;
  const trend = relativeSlope > 0.01 ? 'up' : relativeSlope < -0.01 ? 'down' : 'flat';

  return {
    ready: true,
    series: [...historicalSeries, ...forecastPoints],
    forecastPoints,
    trend,
    monthlySlope: Math.round(revReg.slope),
    rSquared: Number(revReg.rSquared.toFixed(2)),
    projectedTotalRevenue: forecastPoints.reduce((sum, item) => sum + item.forecastRevenue, 0),
    projectedAvgOccupancy: Number((forecastPoints.reduce((sum, item) => sum + item.forecastOccupancy, 0) / forecastPoints.length).toFixed(1)),
    projectedAvgRevpar: Math.round(forecastPoints.reduce((sum, item) => sum + item.forecastRevpar, 0) / forecastPoints.length),
  };
}

/**
 * Phân tích tính mùa vụ (Seasonality Index) và Ma trận nhiệt Khu vực × Tháng.
 */
export function buildSeasonalityAnalysis(performanceRecords = []) {
  if (!performanceRecords.length) {
    return {
      monthly: [],
      peakMonth: null,
      lowMonth: null,
      heatmap: { months: [], rows: [] },
    };
  }

  const byMonth = new Map();
  const byCityMonth = new Map();
  const cityTotals = new Map();

  performanceRecords.forEach((record) => {
    const month = String(record.month).slice(0, 7);
    const city = record.city || 'Khác';
    const revenue = Number(record.roomRevenue || 0);
    const sold = Number(record.roomsSold || 0);
    const available = Number(record.roomsAvailable || 0);

    const m = byMonth.get(month) || { month, revenue: 0, sold: 0, available: 0 };
    m.revenue += revenue;
    m.sold += sold;
    m.available += available;
    byMonth.set(month, m);

    cityTotals.set(city, (cityTotals.get(city) || 0) + revenue);

    const cmKey = `${city}|${month}`;
    const cm = byCityMonth.get(cmKey) || { revenue: 0, sold: 0, available: 0 };
    cm.revenue += revenue;
    cm.sold += sold;
    cm.available += available;
    byCityMonth.set(cmKey, cm);
  });

  const sortedMonths = [...byMonth.values()].sort((a, b) => a.month.localeCompare(b.month));
  const avgMonthlyRevenue = sortedMonths.reduce((sum, item) => sum + item.revenue, 0) / sortedMonths.length;

  const monthly = sortedMonths.map((item) => {
    const index = avgMonthlyRevenue > 0 ? Number(((item.revenue / avgMonthlyRevenue) * 100).toFixed(1)) : 100;
    const occupancy = item.available > 0 ? Number(((item.sold / item.available) * 100).toFixed(1)) : 0;
    const revpar = item.available > 0 ? Math.round(item.revenue / item.available) : 0;
    const season = index >= 110 ? 'Cao điểm' : index < 90 ? 'Thấp điểm' : 'Trung bình';
    return {
      month: item.month,
      revenue: item.revenue,
      occupancy,
      revpar,
      seasonalityIndex: index,
      season,
    };
  });

  const peakMonth = [...monthly].sort((a, b) => b.seasonalityIndex - a.seasonalityIndex)[0] || null;
  const lowMonth = [...monthly].sort((a, b) => a.seasonalityIndex - b.seasonalityIndex)[0] || null;

  const monthKeys = sortedMonths.map((item) => item.month);
  const topCities = [...cityTotals.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10)
    .map(([city]) => city);

  const rows = topCities.map((city) => {
    const cells = monthKeys.map((month) => {
      const entry = byCityMonth.get(`${city}|${month}`);
      if (!entry || entry.available <= 0) {
        return { month, occupancy: null, revpar: null, revenue: 0, level: 'none' };
      }
      const occupancy = Number(((entry.sold / entry.available) * 100).toFixed(1));
      const revpar = Math.round(entry.revenue / entry.available);
      const level = occupancy >= 78 ? 'high' : occupancy >= 62 ? 'mid-high' : occupancy >= 45 ? 'mid' : 'low';
      return { month, occupancy, revpar, revenue: entry.revenue, level };
    });
    return { city, cells };
  });

  return {
    monthly,
    peakMonth,
    lowMonth,
    heatmap: { months: monthKeys, rows },
  };
}

/**
 * Phân tích Pareto 80/20 (ABC Classification) theo doanh thu khách sạn.
 */
export function buildParetoAnalysis(hotelSummaries = []) {
  const valid = [...hotelSummaries]
    .filter((item) => Number.isFinite(item.revenue) && item.revenue > 0)
    .sort((a, b) => b.revenue - a.revenue);

  const totalRevenue = valid.reduce((sum, item) => sum + item.revenue, 0);
  if (!valid.length || totalRevenue <= 0) {
    return {
      items: [],
      summary: {
        groupACount: 0,
        groupAPercent: 0,
        groupARevenueShare: 0,
        groupBCount: 0,
        groupCCount: 0,
        totalRevenue: 0,
      },
    };
  }

  let running = 0;
  const items = valid.map((item, index) => {
    const prevCumulative = (running / totalRevenue) * 100;
    running += item.revenue;
    const cumulativePercent = Number(((running / totalRevenue) * 100).toFixed(1));
    const revenueShare = Number(((item.revenue / totalRevenue) * 100).toFixed(1));
    const abcClass = index === 0 || prevCumulative < 80 ? 'A' : prevCumulative < 95 ? 'B' : 'C';

    return {
      hotelId: item.hotelId,
      hotel: item.hotel,
      city: item.city,
      revenue: item.revenue,
      revenueShare,
      cumulativePercent,
      abcClass,
    };
  });

  const groupA = items.filter((item) => item.abcClass === 'A');
  const groupB = items.filter((item) => item.abcClass === 'B');
  const groupC = items.filter((item) => item.abcClass === 'C');

  return {
    items,
    summary: {
      groupACount: groupA.length,
      groupAPercent: Number(((groupA.length / items.length) * 100).toFixed(1)),
      groupARevenueShare: Number((groupA.reduce((sum, item) => sum + item.revenueShare, 0)).toFixed(1)),
      groupBCount: groupB.length,
      groupCCount: groupC.length,
      totalRevenue,
    },
  };
}

/**
 * Thống kê phân phối giá (Min, Q1, Median, Q3, Max, Mean, StdDev, CV%) theo phân khúc.
 */
export function buildPriceDistributionStats(priceRecords = [], groupBy = 'stars') {
  const groups = new Map();

  priceRecords.forEach((record) => {
    const price = Number(record.price);
    if (!Number.isFinite(price) || price <= 0) return;

    const label = groupBy === 'city'
      ? (record.city || 'Khác')
      : (record.stars ? `${record.stars} sao` : 'Chưa xếp hạng');
    const list = groups.get(label) || [];
    list.push(price);
    groups.set(label, list);
  });

  return [...groups.entries()]
    .map(([label, values]) => {
      const sorted = [...values].sort((a, b) => a - b);
      const mean = sorted.reduce((sum, val) => sum + val, 0) / sorted.length;
      const variance = sorted.reduce((sum, val) => sum + (val - mean) ** 2, 0) / sorted.length;
      const stdDev = Math.sqrt(variance);
      const cvPercent = mean > 0 ? Number(((stdDev / mean) * 100).toFixed(1)) : 0;

      return {
        label,
        count: sorted.length,
        min: Math.round(sorted[0]),
        q1: Math.round(quantile(sorted, 0.25)),
        median: Math.round(quantile(sorted, 0.5)),
        q3: Math.round(quantile(sorted, 0.75)),
        max: Math.round(sorted[sorted.length - 1]),
        mean: Math.round(mean),
        stdDev: Math.round(stdDev),
        cvPercent,
      };
    })
    .sort((a, b) => b.median - a.median);
}

/**
 * Tạo bản tóm tắt điều hành tự động (Automated Executive Narrative) từ dữ liệu thực.
 */
export function buildExecutiveSummary({
  hotels = [],
  priceRecords = [],
  performanceRecords = [],
  anomalies = [],
} = {}) {
  const highlights = [];

  if (performanceRecords.length) {
    const byCity = new Map();
    const byHotel = new Map();
    const byMonth = new Map();

    performanceRecords.forEach((record) => {
      const city = record.city || 'Khác';
      const rev = Number(record.roomRevenue || 0);
      const sold = Number(record.roomsSold || 0);
      const avail = Number(record.roomsAvailable || 0);

      byCity.set(city, (byCity.get(city) || 0) + rev);

      const h = byHotel.get(record.hotelId) || { hotelId: record.hotelId, hotel: record.hotel, rev: 0, avail: 0 };
      h.rev += rev;
      h.avail += avail;
      byHotel.set(record.hotelId, h);

      const month = String(record.month).slice(0, 7);
      const m = byMonth.get(month) || { month, revenue: 0, roomsSold: 0, roomsAvailable: 0 };
      m.revenue += rev;
      m.roomsSold += sold;
      m.roomsAvailable += avail;
      byMonth.set(month, m);
    });

    const topCity = [...byCity.entries()].sort((a, b) => b[1] - a[1])[0];
    if (topCity) {
      highlights.push({
        id: 'top-city',
        tone: 'positive',
        label: 'Thị trường dẫn đầu',
        text: `${topCity[0]} dẫn đầu doanh thu phòng với ${(topCity[1] / 1e9).toFixed(1)} tỷ ₫.`,
        to: '/revenue',
      });
    }

    const topRevparHotel = [...byHotel.values()]
      .filter((item) => item.avail > 0)
      .map((item) => ({ ...item, revpar: item.rev / item.avail }))
      .sort((a, b) => b.revpar - a.revpar)[0];
    if (topRevparHotel) {
      highlights.push({
        id: 'top-hotel',
        tone: 'info',
        label: 'Hiệu suất cao nhất',
        text: `${topRevparHotel.hotel} đạt RevPAR cao nhất (${Math.round(topRevparHotel.revpar).toLocaleString('vi-VN')} ₫/đêm).`,
        to: `/hotels/${topRevparHotel.hotelId}`,
      });
    }

    const monthlyArr = [...byMonth.values()]
      .sort((a, b) => a.month.localeCompare(b.month))
      .map((m) => ({
        month: m.month,
        revenue: m.revenue,
        occupancy: m.roomsAvailable ? (m.roomsSold / m.roomsAvailable) * 100 : 0,
        revpar: m.roomsAvailable ? m.revenue / m.roomsAvailable : 0,
      }));
    const forecast = buildPerformanceForecast(monthlyArr, 3);
    if (forecast.ready) {
      const trendText = forecast.trend === 'up'
        ? 'xu hướng tăng trưởng'
        : forecast.trend === 'down'
          ? 'xu hướng giảm nhẹ'
          : 'xu hướng đi ngang ổn định';
      highlights.push({
        id: 'forecast',
        tone: forecast.trend === 'down' ? 'warning' : 'positive',
        label: 'Dự báo 3 tháng tới',
        text: `Doanh thu dự kiến đạt ${(forecast.projectedTotalRevenue / 1e9).toFixed(1)} tỷ ₫ (${trendText}, R²=${forecast.rSquared}).`,
        to: '/forecast',
      });
    }
  }

  if (anomalies.length > 0) {
    highlights.push({
      id: 'anomalies',
      tone: 'warning',
      label: 'Cảnh báo định giá',
      text: `Phát hiện ${anomalies.length} snapshot giá lệch ≥ 30% so với trung vị phân khúc cần rà soát.`,
      to: '/anomalies',
    });
  } else if (priceRecords.length > 0 && hotels.length > 0) {
    highlights.push({
      id: 'price-stable',
      tone: 'info',
      label: 'Mặt bằng giá ổn định',
      text: `Đang theo dõi ${priceRecords.length} snapshot giá trên ${hotels.length} khách sạn, chưa ghi nhận điểm lệch ≥ 30%.`,
      to: '/prices',
    });
  }

  return highlights;
}
