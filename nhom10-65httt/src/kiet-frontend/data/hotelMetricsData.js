export const INITIAL_ROOM_RECORDS = [
  {
    id: 'RM-01',
    hotel: 'Grand Heritage Hanoi',
    city: 'Hà Nội',
    starRating: 5,
    roomType: 'Deluxe King',
    price: 2450000,
    roomsSold: 84,
    totalRooms: 100,
    date: '2026-11-15',
  },
  {
    id: 'RM-02',
    hotel: 'Grand Heritage Hanoi',
    city: 'Hà Nội',
    starRating: 5,
    roomType: 'Executive Suite',
    price: 4200000,
    roomsSold: 38,
    totalRooms: 50,
    date: '2026-11-15',
  },
  {
    id: 'RM-03',
    hotel: 'Ocean Breeze Da Nang',
    city: 'Đà Nẵng',
    starRating: 4,
    roomType: 'Standard Twin',
    price: 1350000,
    roomsSold: 72,
    totalRooms: 90,
    date: '2026-11-16',
  },
  {
    id: 'RM-04',
    hotel: 'Ocean Breeze Da Nang',
    city: 'Đà Nẵng',
    starRating: 4,
    roomType: 'Deluxe King',
    price: 1950000,
    roomsSold: 56,
    totalRooms: 70,
    date: '2026-11-16',
  },
  {
    id: 'RM-05',
    hotel: 'Saigon Central Boutique',
    city: 'TP. Hồ Chí Minh',
    starRating: 4,
    roomType: 'Standard Twin',
    price: 1480000,
    roomsSold: 64,
    totalRooms: 80,
    date: '2026-11-17',
  },
  {
    id: 'RM-06',
    hotel: 'Saigon Central Boutique',
    city: 'TP. Hồ Chí Minh',
    starRating: 4,
    roomType: 'Executive Suite',
    price: 3600000,
    roomsSold: 27,
    totalRooms: 40,
    date: '2026-11-17',
  },
];

export function calculateHotelMetrics(records) {
  if (!records.length) {
    return {
      avgPrice: 0,
      adr: 0,
      occupancyRate: 0,
      revpar: 0,
      totalRevenue: 0,
    };
  }

  let totalRevenue = 0;
  let totalRoomsSold = 0;
  let totalAvailableRooms = 0;
  let priceSum = 0;

  records.forEach((item) => {
    const revenue = item.price * item.roomsSold;
    totalRevenue += revenue;
    totalRoomsSold += item.roomsSold;
    totalAvailableRooms += item.totalRooms;
    priceSum += item.price;
  });

  const avgPrice = Math.round(priceSum / records.length);
  const adr = totalRoomsSold > 0 ? Math.round(totalRevenue / totalRoomsSold) : 0;
  const occupancyRate =
    totalAvailableRooms > 0
      ? Number(((totalRoomsSold / totalAvailableRooms) * 100).toFixed(1))
      : 0;
  const revpar =
    totalAvailableRooms > 0 ? Math.round(totalRevenue / totalAvailableRooms) : 0;

  return {
    avgPrice,
    adr,
    occupancyRate,
    revpar,
    totalRevenue,
  };
}

export function groupByRoomType(records) {
  const map = new Map();

  records.forEach((item) => {
    const current = map.get(item.roomType) || {
      roomType: item.roomType,
      totalPrice: 0,
      count: 0,
      revenue: 0,
    };
    current.totalPrice += item.price;
    current.count += 1;
    current.revenue += item.price * item.roomsSold;
    map.set(item.roomType, current);
  });

  return Array.from(map.values()).map((entry) => ({
    roomType: entry.roomType,
    avgPrice: Math.round(entry.totalPrice / entry.count),
    revenueMillion: Number((entry.revenue / 1_000_000).toFixed(2)),
  }));
}

export function formatVND(value) {
  return new Intl.NumberFormat('vi-VN', {
    style: 'currency',
    currency: 'VND',
    maximumFractionDigits: 0,
  }).format(value);
}