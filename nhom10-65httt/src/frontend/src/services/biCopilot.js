/**
 * BI Copilot Engine:
 * Tổng hợp toàn bộ danh mục dữ liệu (không giới hạn 15 khách sạn) để trả lời câu hỏi
 * phân tích kinh doanh khách sạn bằng tiếng Việt với số liệu thực, bảng đối chiếu và khuyến nghị.
 */
import { buildSmartInsights, calculateHotelKpis } from './kpiInsights.js';
import { detectPriceAnomalies } from './priceAnomalies.js';
import {
  buildParetoAnalysis,
  buildPerformanceForecast,
  buildPriceDistributionStats,
  buildSeasonalityAnalysis,
} from './advancedAnalytics.js';

const fmtMoney = (value) => `${new Intl.NumberFormat('vi-VN').format(Math.round(value || 0))} ₫`;
const fmtBillion = (value) => `${((value || 0) / 1e9).toFixed(2)} tỷ ₫`;
const fmtMillion = (value) => `${((value || 0) / 1e6).toFixed(2)} tr ₫`;

function normalizeText(value) {
  return String(value || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .trim();
}

/**
 * Xây dựng ngữ cảnh phân tích toàn diện từ toàn bộ dữ liệu hiện có.
 */
export function buildCopilotContext({ hotels = [], priceRecords = [], performanceRecords = [] } = {}) {
  const kpis = calculateHotelKpis(performanceRecords);
  const anomalies = detectPriceAnomalies(priceRecords);
  const smartInsights = buildSmartInsights(hotels, priceRecords, performanceRecords);
  const pareto = buildParetoAnalysis(kpis);
  const seasonality = buildSeasonalityAnalysis(performanceRecords);
  const priceStats = buildPriceDistributionStats(priceRecords, 'stars');

  const totalRevenue = kpis.reduce((sum, item) => sum + item.revenue, 0);
  const totalSold = kpis.reduce((sum, item) => sum + item.roomsSold, 0);
  const totalAvailable = kpis.reduce((sum, item) => sum + item.roomsAvailable, 0);
  const avgAdr = totalSold > 0 ? Math.round(totalRevenue / totalSold) : 0;
  const avgOccupancy = totalAvailable > 0 ? Number(((totalSold / totalAvailable) * 100).toFixed(1)) : 0;
  const avgRevpar = totalAvailable > 0 ? Math.round(totalRevenue / totalAvailable) : 0;
  const avgSnapshotPrice = priceRecords.length
    ? Math.round(priceRecords.reduce((sum, item) => sum + Number(item.price || 0), 0) / priceRecords.length)
    : 0;

  // Tổng hợp theo thành phố
  const cityMap = new Map();
  kpis.forEach((item) => {
    const city = item.city || 'Khác';
    const cur = cityMap.get(city) || { city, hotels: 0, revenue: 0, roomsSold: 0, roomsAvailable: 0 };
    cur.hotels += 1;
    cur.revenue += item.revenue;
    cur.roomsSold += item.roomsSold;
    cur.roomsAvailable += item.roomsAvailable;
    cityMap.set(city, cur);
  });
  const cityRanking = [...cityMap.values()]
    .map((item) => ({
      ...item,
      adr: item.roomsSold > 0 ? Math.round(item.revenue / item.roomsSold) : 0,
      occupancy: item.roomsAvailable > 0 ? Number(((item.roomsSold / item.roomsAvailable) * 100).toFixed(1)) : 0,
      revpar: item.roomsAvailable > 0 ? Math.round(item.revenue / item.roomsAvailable) : 0,
    }))
    .sort((a, b) => b.revenue - a.revenue);

  // Chuỗi tháng để dự báo
  const monthlyMap = new Map();
  performanceRecords.forEach((record) => {
    const month = String(record.month).slice(0, 7);
    const cur = monthlyMap.get(month) || { month, revenue: 0, roomsSold: 0, roomsAvailable: 0 };
    cur.revenue += Number(record.roomRevenue || 0);
    cur.roomsSold += Number(record.roomsSold || 0);
    cur.roomsAvailable += Number(record.roomsAvailable || 0);
    monthlyMap.set(month, cur);
  });
  const monthly = [...monthlyMap.values()]
    .sort((a, b) => a.month.localeCompare(b.month))
    .map((item) => ({
      month: item.month,
      revenue: item.revenue,
      occupancy: item.roomsAvailable > 0 ? (item.roomsSold / item.roomsAvailable) * 100 : 0,
      revpar: item.roomsAvailable > 0 ? item.revenue / item.roomsAvailable : 0,
    }));
  const forecast = buildPerformanceForecast(monthly, 3);

  return {
    hotels,
    priceRecords,
    performanceRecords,
    kpis,
    anomalies,
    smartInsights,
    pareto,
    seasonality,
    priceStats,
    cityRanking,
    forecast,
    totals: {
      hotelCount: hotels.length,
      priceCount: priceRecords.length,
      performanceCount: performanceRecords.length,
      totalRevenue,
      avgAdr,
      avgOccupancy,
      avgRevpar,
      avgSnapshotPrice,
    },
  };
}

/**
 * Tạo câu trả lời BI chuyên sâu có kèm chỉ số nổi bật và bảng dữ liệu chi tiết.
 */
export function answerBiQuestionLocally(question = '', context, role = 'user') {
  const q = normalizeText(question);
  const {
    hotels,
    kpis,
    anomalies,
    smartInsights,
    pareto,
    seasonality,
    priceStats,
    cityRanking,
    forecast,
    totals,
  } = context;

  if (!totals.hotelCount && !totals.priceCount && !totals.performanceCount) {
    return {
      text: 'Hiện chưa có dữ liệu khách sạn, giá phòng hoặc vận hành trong phạm vi đang chọn để phân tích.',
      highlights: [],
      table: null,
      source: 'local',
    };
  }

  // 1. Kiểm tra nếu người dùng hỏi trực tiếp về một khách sạn cụ thể
  const matchedHotel = q.length >= 3
    ? hotels.find((hotel) => {
        const nameNorm = normalizeText(hotel.name);
        return nameNorm.length >= 4 && (q.includes(nameNorm) || nameNorm.includes(q));
      })
    : null;

  if (matchedHotel) {
    const kpi = kpis.find((item) => item.hotelId === matchedHotel.id);
    const insight = smartInsights.find((item) => item.hotelId === matchedHotel.id);
    const hotelAnomalies = anomalies.filter((item) => item.hotelId === matchedHotel.id);
    const lines = [
      `### Hồ sơ phân tích: ${matchedHotel.name}`,
      `- **Khu vực & Phân khúc:** ${matchedHotel.city}${matchedHotel.stars ? ` · ${matchedHotel.stars} sao` : ''}`,
      kpi
        ? `- **Hiệu quả vận hành:** Doanh thu **${fmtBillion(kpi.revenue)}**, ADR **${fmtMoney(kpi.adr)}**, Công suất **${kpi.occupancy}%**, RevPAR **${fmtMoney(kpi.revpar)}** (${kpi.tier}).`
        : '- **Hiệu quả vận hành:** Chưa có dữ liệu vận hành theo tháng.',
      insight
        ? `### Khuyến nghị định giá\n- **${insight.title}:** ${insight.description} (Giá đề xuất: **${fmtMoney(insight.targetPrice)}**, độ tin cậy ${insight.confidence}%).`
        : '',
      hotelAnomalies.length
        ? `### Cảnh báo giá bất thường\n- Ghi nhận **${hotelAnomalies.length}** snapshot lệch ≥ 30% so với trung vị đối chứng (mức lệch lớn nhất: **${hotelAnomalies[0].deviationPercent > 0 ? '+' : ''}${hotelAnomalies[0].deviationPercent}%**).`
        : '',
    ].filter(Boolean);

    return {
      text: lines.join('\n'),
      highlights: [
        { label: 'Giá TB snapshot', value: matchedHotel.base ? fmtMillion(matchedHotel.base) : '—' },
        { label: 'RevPAR', value: kpi ? fmtMillion(kpi.revpar) : '—' },
        { label: 'Công suất', value: kpi ? `${kpi.occupancy}%` : '—' },
        { label: 'Doanh thu', value: kpi ? fmtBillion(kpi.revenue) : '—' },
      ],
      table: null,
      source: 'local',
    };
  }

  // 2. Bất thường giá / Anomaly
  if (q.includes('bat thuong') || q.includes('snapshot') || q.includes('lech gia') || q.includes('ngoai le') || q.includes('kiem tra')) {
    const high = anomalies.filter((item) => item.direction === 'high');
    const low = anomalies.filter((item) => item.direction === 'low');
    const top = anomalies.slice(0, 6);

    const text = anomalies.length
      ? [
          '### Phân tích giá phòng bất thường',
          `- Hệ thống rà soát **${totals.priceCount} snapshot** trên **${totals.hotelCount} khách sạn**, phát hiện **${anomalies.length} tín hiệu lệch ≥ 30%** so với trung vị nhóm đối chứng (≥ 3 khách sạn cùng thành phố, hạng sao, loại phòng).`,
          `- Trong đó có **${high.length}** điểm giá cao bất thường và **${low.length}** điểm giá thấp bất thường.`,
          '### Hành động đề xuất',
          `- Ưu tiên xác minh nguồn gốc của **${top[0].hotel}** (${top[0].deviationPercent > 0 ? '+' : ''}${top[0].deviationPercent}% so với trung vị ${fmtMoney(top[0].benchmark)}).`,
          '- Kiểm tra xem chênh lệch xuất phát từ hạng phòng cao cấp/Villa hay lỗi nhập liệu trước khi đưa vào báo cáo định giá.',
        ].join('\n')
      : `### Trạng thái chất lượng giá\n- Đã rà soát toàn bộ **${totals.priceCount} snapshot**, chưa ghi nhận điểm giá nào lệch ≥ 30% so với trung vị nhóm đối chứng.`;

    return {
      text,
      highlights: [
        { label: 'Tổng bất thường', value: String(anomalies.length) },
        { label: 'Giá cao bất thường', value: String(high.length) },
        { label: 'Giá thấp bất thường', value: String(low.length) },
        { label: 'Tổng snapshot quét', value: String(totals.priceCount) },
      ],
      table: top.length
        ? {
            columns: ['Khách sạn', 'Khu vực', 'Giá ghi nhận', 'Trung vị', 'Chênh lệch'],
            rows: top.map((item) => ({
              hotelId: item.hotelId,
              cells: [
                item.hotel,
                item.city,
                fmtMillion(item.price),
                fmtMillion(item.benchmark),
                `${item.deviationPercent > 0 ? '+' : ''}${item.deviationPercent}%`,
              ],
            })),
          }
        : null,
      source: 'local',
    };
  }

  // 3. Dự báo & Mùa vụ
  if (q.includes('du bao') || q.includes('mua vu') || q.includes('cao diem') || q.includes('thap diem') || q.includes('xu huong') || q.includes('ky toi')) {
    const trendLabel = forecast.trend === 'up'
      ? 'tăng trưởng tích cực'
      : forecast.trend === 'down'
        ? 'suy giảm nhẹ'
        : 'đi ngang ổn định';

    const text = forecast.ready
      ? [
          '### Dự báo hiệu quả kinh doanh 3 tháng tới (OLS)',
          `- Tổng doanh thu dự báo đạt **${fmtBillion(forecast.projectedTotalRevenue)}**, công suất trung bình **${forecast.projectedAvgOccupancy}%**, RevPAR trung bình **${fmtMoney(forecast.projectedAvgRevpar)}**.`,
          `- Mô hình hồi quy tuyến tính ghi nhận **${trendLabel}** với hệ số xác định **R² = ${forecast.rSquared}**.`,
          seasonality.peakMonth && seasonality.lowMonth
            ? `### Phân tích tính mùa vụ\n- **Cao điểm:** Tháng **${seasonality.peakMonth.month}** đạt chỉ số mùa vụ **${seasonality.peakMonth.seasonalityIndex}%** (công suất ${seasonality.peakMonth.occupancy}%).\n- **Thấp điểm:** Tháng **${seasonality.lowMonth.month}** chỉ đạt **${seasonality.lowMonth.seasonalityIndex}%** (công suất ${seasonality.lowMonth.occupancy}%).`
            : '',
          '### Khuyến nghị chiến lược',
          '- Chủ động mở bán sớm và nâng giá từ 5–8% trong giai đoạn chỉ số mùa vụ ≥ 110%.',
          '- Triển khai gói kích cầu/ưu đãi dài ngày ở các tháng thấp điểm (< 90%) để bảo vệ công suất.',
        ].filter(Boolean).join('\n')
      : '### Chưa đủ chuỗi thời gian\n- Cần tối thiểu 3 tháng dữ liệu vận hành để xây dựng mô hình dự báo.';

    return {
      text,
      highlights: forecast.ready
        ? [
            { label: 'Dự báo 3 tháng', value: fmtBillion(forecast.projectedTotalRevenue) },
            { label: 'Công suất dự báo', value: `${forecast.projectedAvgOccupancy}%` },
            { label: 'Độ khớp R²', value: String(forecast.rSquared) },
            { label: 'Tháng cao điểm', value: seasonality.peakMonth?.month || '—' },
          ]
        : [],
      table: forecast.ready
        ? {
            columns: ['Tháng dự báo', 'Doanh thu dự kiến', 'Công suất', 'RevPAR'],
            rows: forecast.forecastPoints.map((item) => ({
              cells: [
                item.month,
                fmtBillion(item.forecastRevenue),
                `${item.forecastOccupancy}%`,
                fmtMillion(item.forecastRevpar),
              ],
            })),
          }
        : null,
      source: 'local',
    };
  }

  // 4. Rủi ro công suất / Cần can thiệp
  if (q.includes('rui ro') || q.includes('cong suat') || q.includes('can thiep') || q.includes('thap') || q.includes('yeu')) {
    const lowOcc = [...kpis].sort((a, b) => a.occupancy - b.occupancy).slice(0, 6);
    const warnings = smartInsights.filter((item) => item.type === 'warning' || item.type === 'risk');

    const text = [
      '### Cảnh báo rủi ro công suất & giá',
      `- Phát hiện **${warnings.length} khách sạn** nằm trong nhóm cảnh báo công suất thấp (< 50%) hoặc định giá cao hơn phân khúc > 15%.`,
      lowOcc.length
        ? `- Khách sạn có công suất thấp nhất hiện tại là **${lowOcc[0].hotel}** (${lowOcc[0].city}) với **${lowOcc[0].occupancy}%** và RevPAR **${fmtMoney(lowOcc[0].revpar)}**.`
        : '- Chưa có dữ liệu công suất theo khách sạn.',
      '### Đề xuất can thiệp',
      '- Rà soát lại độ chênh giữa giá niêm yết và trung vị cùng khu vực; cân nhắc giảm giá có kiểm soát 5–7% hoặc tung gói combo để kéo công suất lên trên ngưỡng 65%.',
    ].join('\n');

    return {
      text,
      highlights: [
        { label: 'Công suất TB toàn hệ thống', value: `${totals.avgOccupancy}%` },
        { label: 'Cần can thiệp', value: `${warnings.length} KS` },
        { label: 'Thấp nhất', value: lowOcc[0] ? `${lowOcc[0].occupancy}%` : '—' },
      ],
      table: lowOcc.length
        ? {
            columns: ['Khách sạn', 'Khu vực', 'Công suất', 'ADR', 'RevPAR'],
            rows: lowOcc.map((item) => ({
              hotelId: item.hotelId,
              cells: [item.hotel, item.city, `${item.occupancy}%`, fmtMillion(item.adr), fmtMillion(item.revpar)],
            })),
          }
        : null,
      source: 'local',
    };
  }

  // 5. Cơ hội tăng giá / Tối ưu giá
  if (q.includes('tang gia') || q.includes('co hoi') || q.includes('toi uu') || q.includes('dinh gia')) {
    const growth = smartInsights.filter((item) => item.type === 'growth').sort((a, b) => b.occupancy - a.occupancy);
    const topGrowth = growth.slice(0, 6);

    const text = [
      '### Cơ hội tối ưu & tăng giá phòng',
      `- Xác định được **${growth.length} khách sạn** đạt công suất cao (≥ 75%) trong khi giá trung bình chưa vượt quá 105% trung vị phân khúc.`,
      topGrowth.length
        ? `- Ứng viên nổi bật nhất: **${topGrowth[0].hotel}** (${topGrowth[0].city}) đạt công suất **${topGrowth[0].occupancy}%**, giá hiện tại **${fmtMoney(topGrowth[0].avgPrice)}**, có thể thử nghiệm nâng lên **${fmtMoney(topGrowth[0].targetPrice)}** (+5%).`
        : '- Hiện chưa có khách sạn nào thỏa đồng thời ngưỡng công suất ≥ 75% và giá thấp hơn phân khúc.',
      priceStats.length
        ? `- Phân khúc dẫn đầu giá trung vị là **${priceStats[0].label}** (${fmtMoney(priceStats[0].median)}, hệ số biến thiên CV = ${priceStats[0].cvPercent}%).`
        : '',
    ].filter(Boolean).join('\n');

    return {
      text,
      highlights: [
        { label: 'Cơ hội tăng giá', value: `${growth.length} KS` },
        { label: 'Giá TB danh mục', value: fmtMillion(totals.avgSnapshotPrice) },
        { label: 'ADR bình quân', value: fmtMillion(totals.avgAdr) },
      ],
      table: topGrowth.length
        ? {
            columns: ['Khách sạn', 'Công suất', 'Giá hiện tại', 'Giá đề xuất', 'Độ tin cậy'],
            rows: topGrowth.map((item) => ({
              hotelId: item.hotelId,
              cells: [
                item.hotel,
                `${item.occupancy}%`,
                fmtMillion(item.avgPrice),
                fmtMillion(item.targetPrice),
                `${item.confidence}%`,
              ],
            })),
          }
        : null,
      source: 'local',
    };
  }

  // 6. Khu vực / Thành phố / Pareto / Top doanh thu
  if (q.includes('khu vuc') || q.includes('thanh pho') || q.includes('pareto') || q.includes('80/20') || q.includes('top') || q.includes('doanh thu')) {
    const topCities = cityRanking.slice(0, 6);
    const text = [
      '### Phân tích doanh thu theo khu vực & Pareto 80/20',
      topCities.length
        ? `- Thị trường dẫn đầu là **${topCities[0].city}** với **${fmtBillion(topCities[0].revenue)}** (${topCities[0].hotels} khách sạn, RevPAR **${fmtMoney(topCities[0].revpar)}**, công suất **${topCities[0].occupancy}%**).`
        : '- Chưa có dữ liệu doanh thu theo khu vực.',
      pareto.items.length
        ? `- **Phân loại ABC (Pareto):** Nhóm A gồm **${pareto.summary.groupACount} khách sạn** (${pareto.summary.groupAPercent}% danh mục) nhưng đóng góp tới **${pareto.summary.groupARevenueShare}% tổng doanh thu** toàn hệ thống.`
        : '',
      '### Khuyến nghị phân bổ nguồn lực',
      '- Tập trung giữ ổn định giá và chất lượng dịch vụ cho nhóm A, đồng thời tối ưu công suất cho nhóm B để mở rộng biên doanh thu.',
    ].filter(Boolean).join('\n');

    return {
      text,
      highlights: [
        { label: 'Tổng doanh thu', value: fmtBillion(totals.totalRevenue) },
        { label: 'Thị trường #1', value: topCities[0]?.city || '—' },
        { label: 'Nhóm A (Pareto)', value: `${pareto.summary.groupACount} KS (${pareto.summary.groupARevenueShare}%)` },
      ],
      table: topCities.length
        ? {
            columns: ['Khu vực', 'Số KS', 'Doanh thu', 'Công suất', 'RevPAR'],
            rows: topCities.map((item) => ({
              cells: [item.city, String(item.hotels), fmtBillion(item.revenue), `${item.occupancy}%`, fmtMillion(item.revpar)],
            })),
          }
        : null,
      source: 'local',
    };
  }

  // 7. Mặc định: Báo cáo tổng quan điều hành toàn danh mục (Full Executive Briefing)
  const topHotels = kpis.slice(0, 5);
  const growthCount = smartInsights.filter((item) => item.type === 'growth').length;
  const riskCount = smartInsights.filter((item) => item.type === 'warning' || item.type === 'risk').length;

  const text = [
    role === 'admin'
      ? '### Báo cáo giám sát vận hành & dữ liệu toàn danh mục'
      : '### Tổng quan phân tích thị trường & cơ hội kinh doanh',
    `- Quy mô phân tích: **${totals.hotelCount} khách sạn**, **${totals.priceCount} snapshot giá**, **${totals.performanceCount} bản ghi vận hành**.`,
    `- Chỉ số cốt lõi: Tổng doanh thu **${fmtBillion(totals.totalRevenue)}**, ADR **${fmtMoney(totals.avgAdr)}**, Công suất **${totals.avgOccupancy}%**, RevPAR **${fmtMoney(totals.avgRevpar)}**.`,
    topHotels.length
      ? `- Dẫn đầu RevPAR là **${topHotels[0].hotel}** (${topHotels[0].city}) với **${fmtMoney(topHotels[0].revpar)}/đêm** và công suất **${topHotels[0].occupancy}%**.`
      : '',
    '### Tín hiệu & hành động ưu tiên',
    `- **Cơ hội tăng giá:** ${growthCount} khách sạn có công suất cao (≥ 75%) và dư địa điều chỉnh giá.`,
    `- **Rủi ro cần xử lý:** ${riskCount} khách sạn cần tối ưu công suất/giá và **${anomalies.length} snapshot** lệch ≥ 30% so với trung vị phân khúc.`,
    forecast.ready
      ? `- **Triển vọng 3 tháng tới:** Dự báo đạt **${fmtBillion(forecast.projectedTotalRevenue)}** (R² = ${forecast.rSquared}).`
      : '',
  ].filter(Boolean).join('\n');

  return {
    text,
    highlights: [
      { label: 'Tổng doanh thu', value: fmtBillion(totals.totalRevenue) },
      { label: 'ADR bình quân', value: fmtMillion(totals.avgAdr) },
      { label: 'Công suất TB', value: `${totals.avgOccupancy}%` },
      { label: 'RevPAR TB', value: fmtMillion(totals.avgRevpar) },
    ],
    table: topHotels.length
      ? {
          columns: ['Top khách sạn (RevPAR)', 'Khu vực', 'ADR', 'Công suất', 'RevPAR'],
          rows: topHotels.map((item) => ({
            hotelId: item.hotelId,
            cells: [item.hotel, item.city, fmtMillion(item.adr), `${item.occupancy}%`, fmtMillion(item.revpar)],
          })),
        }
      : null,
    source: 'local',
  };
}
