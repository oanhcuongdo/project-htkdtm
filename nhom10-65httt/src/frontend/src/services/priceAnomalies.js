function median(values) {
  const sorted = [...values].sort((first, second) => first - second);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

function snapshotTime(record) {
  const value = record.capturedAt || record.date || '';
  const timestamp = Date.parse(value);
  return Number.isFinite(timestamp) ? timestamp : 0;
}

function getLatestSnapshots(records) {
  const latestSnapshots = new Map();

  records.forEach((record) => {
    if (!Number.isFinite(Number(record.price)) || Number(record.price) <= 0) return;

    const key = [
      record.hotelId,
      record.roomType,
      record.city,
      record.stars || 0,
      record.stayDate || 'no-stay-date',
      record.currency || 'VND',
    ].join('|');
    const current = latestSnapshots.get(key);
    if (!current || snapshotTime(record) >= snapshotTime(current)) {
      latestSnapshots.set(key, record);
    }
  });

  return [...latestSnapshots.values()];
}

export function detectPriceAnomalies(records = [], { thresholdPercent = 30, minimumPeers = 3 } = {}) {
  return comparePriceSnapshots(getLatestSnapshots(records), { minimumPeers })
    .filter((item) => Math.abs(item.deviationPercent) >= thresholdPercent)
    .sort((first, second) =>
      Math.abs(second.deviationPercent) - Math.abs(first.deviationPercent));
}

export function comparePriceSnapshots(records = [], { minimumPeers = 3 } = {}) {
  const peerGroups = new Map();
  records.forEach((record) => {
    const key = [
      record.city || 'unknown-city',
      record.stars || 0,
      record.roomType || 'unknown-room',
      record.stayDate || 'no-stay-date',
      record.currency || 'VND',
    ].join('|');
    const group = peerGroups.get(key) || [];
    group.push(record);
    peerGroups.set(key, group);
  });

  const comparisons = [];
  peerGroups.forEach((group) => {
    if (group.length < minimumPeers + 1) return;

    group.forEach((record) => {
      const peers = group.filter((peer) => peer.hotelId !== record.hotelId);
      if (peers.length < minimumPeers) return;

      const benchmark = median(peers.map((peer) => Number(peer.price)));
      if (!benchmark) return;
      const deviationPercent = ((Number(record.price) - benchmark) / benchmark) * 100;

      comparisons.push({
        ...record,
        benchmark: Math.round(benchmark),
        deviationPercent: Number(deviationPercent.toFixed(1)),
        direction: deviationPercent > 0 ? 'high' : 'low',
        peerCount: peers.length,
      });
    });
  });

  return comparisons.sort((first, second) =>
    Math.abs(second.deviationPercent) - Math.abs(first.deviationPercent));
}

export function buildPricePositionData(priceRecords = [], performanceRecords = [], options = {}) {
  const performanceByHotel = new Map();
  performanceRecords.forEach((record) => {
    const current = performanceByHotel.get(record.hotelId) || {
      revenue: 0,
      roomsSold: 0,
      roomsAvailable: 0,
    };
    current.revenue += Number(record.roomRevenue || 0);
    current.roomsSold += Number(record.roomsSold || 0);
    current.roomsAvailable += Number(record.roomsAvailable || 0);
    performanceByHotel.set(record.hotelId, current);
  });

  const performance = [...performanceByHotel.entries()].map(([hotelId, item]) => ({
    hotelId,
    revenue: item.revenue,
    occupancy: item.roomsAvailable ? item.roomsSold / item.roomsAvailable * 100 : null,
  }));
  const performanceById = new Map(performance.map((item) => [item.hotelId, item]));

  return comparePriceSnapshots(getLatestSnapshots(priceRecords), options)
    .map((item) => ({
      ...item,
      ...performanceById.get(item.hotelId),
    }))
    .filter((item) => Number.isFinite(item.occupancy));
}
