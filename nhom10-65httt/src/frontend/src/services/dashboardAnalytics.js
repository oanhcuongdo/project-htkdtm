export function getDashboardPeriodRanges(period, now = new Date(), reportYear = 2026) {
  if (period === `Năm ${reportYear}`) {
    const currentStart = new Date(reportYear, 0, 1);
    const currentEnd = new Date(reportYear + 1, 0, 1);
    return {
      current: { start: currentStart, end: currentEnd },
      previous: { start: new Date(reportYear - 1, 0, 1), end: currentStart },
    };
  }

  const months = period === '3 tháng qua' ? 3 : period === '6 tháng qua' ? 6 : 12;
  const currentEnd = new Date(now);
  const currentStart = new Date(now);
  currentStart.setMonth(currentStart.getMonth() - months);
  const previousStart = new Date(currentStart);
  previousStart.setMonth(previousStart.getMonth() - months);

  return {
    current: { start: currentStart, end: currentEnd },
    previous: { start: previousStart, end: currentStart },
  };
}

export function isDateInRange(value, range) {
  const date = new Date(value);
  return Number.isFinite(date.getTime()) && date >= range.start && date < range.end;
}

export function calculatePercentChange(current, previous) {
  if (!Number.isFinite(current) || !Number.isFinite(previous) || previous === 0) return null;
  return (current - previous) / Math.abs(previous) * 100;
}

export function buildDataQualitySummary(priceRecords = [], hotels = []) {
  const seen = new Set();
  const coveredHotels = new Set();
  let duplicateCount = 0;
  let incompleteCount = 0;
  let latestUpdatedAt = null;

  priceRecords.forEach((record) => {
    const stayDate = record.stayDate || record.date;
    const hasRequiredFields = record.hotelId !== null
      && record.hotelId !== undefined
      && Boolean(record.roomType?.trim())
      && Number.isFinite(record.price)
      && record.price > 0
      && Boolean(stayDate);
    if (!hasRequiredFields) {
      incompleteCount += 1;
    } else {
      const key = `${record.hotelId}|${record.roomType.trim().toLowerCase()}|${stayDate}`;
      if (seen.has(key)) duplicateCount += 1;
      else seen.add(key);
    }

    if (record.hotelId !== null && record.hotelId !== undefined) {
      coveredHotels.add(record.hotelId);
    }

    const timestamp = new Date(record.capturedAt || record.date);
    if (Number.isFinite(timestamp.getTime())
      && (!latestUpdatedAt || timestamp > latestUpdatedAt)) {
      latestUpdatedAt = timestamp;
    }
  });

  return {
    totalRecords: priceRecords.length,
    incompleteCount,
    duplicateCount,
    completePercent: priceRecords.length
      ? (priceRecords.length - incompleteCount) / priceRecords.length * 100
      : null,
    hotelsWithPrices: coveredHotels.size,
    hotelCount: hotels.length,
    latestUpdatedAt: latestUpdatedAt?.toISOString() || null,
  };
}

export function buildSystemOverview(hotels = [], priceRecords = [], performanceRecords = []) {
  const latestSnapshotAt = priceRecords.reduce((latest, record) => {
    const timestamp = new Date(record.capturedAt || record.date);
    if (!Number.isFinite(timestamp.getTime())) return latest;
    return !latest || timestamp > latest ? timestamp : latest;
  }, null);

  return {
    hotelCount: hotels.length,
    priceSnapshotCount: priceRecords.length,
    performanceRecordCount: performanceRecords.length,
    latestSnapshotAt: latestSnapshotAt?.toISOString() || null,
  };
}
