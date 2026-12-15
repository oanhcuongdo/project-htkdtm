function median(values) {
  const sorted = [...values].sort((first, second) => first - second);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

export function buildHotelPerformanceMatrix(hotels = []) {
  const validHotels = hotels.filter((hotel) =>
    Number.isFinite(hotel.occupancy) &&
    Number.isFinite(hotel.revpar) &&
    Number.isFinite(hotel.revenue));
  if (!validHotels.length) {
    return { hotels: [], medianOccupancy: 0, medianRevpar: 0, maxRevpar: 0 };
  }

  const medianOccupancy = median(validHotels.map((hotel) => hotel.occupancy));
  const medianRevpar = median(validHotels.map((hotel) => hotel.revpar));

  return {
    medianOccupancy,
    medianRevpar,
    maxRevpar: Math.max(...validHotels.map((hotel) => hotel.revpar)),
    hotels: validHotels.map((hotel) => ({
      ...hotel,
      quadrant: hotel.occupancy >= medianOccupancy
        ? hotel.revpar >= medianRevpar ? 'leader' : 'optimize-rate'
        : hotel.revpar >= medianRevpar ? 'balance-demand' : 'improve',
    })),
  };
}

export function buildHotelPerformanceRadar(hotels = [], limit = 3) {
  const validHotels = hotels.filter((hotel) =>
    ['adr', 'occupancy', 'revpar', 'revenue'].every((metric) =>
      Number.isFinite(hotel[metric])));
  const topHotels = [...validHotels]
    .sort((first, second) => second.revpar - first.revpar)
    .slice(0, limit);
  const metrics = [
    ['adr', 'ADR'],
    ['occupancy', 'Công suất'],
    ['revpar', 'RevPAR'],
    ['revenue', 'Doanh thu'],
  ];
  const maxima = Object.fromEntries(metrics.map(([key]) => [
    key,
    Math.max(0, ...validHotels.map((hotel) => hotel[key])),
  ]));

  return {
    hotels: topHotels,
    data: metrics.map(([key, label]) => ({
      metric: label,
      ...Object.fromEntries(topHotels.map((hotel) => [
        String(hotel.hotelId),
        maxima[key] ? Math.round(hotel[key] / maxima[key] * 100) : 0,
      ])),
    })),
  };
}
