function normalizeSearchValue(value) {
  return String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[đĐ]/g, 'd')
    .toLocaleLowerCase('vi-VN');
}

export function searchHotels(hotels = [], query = '', limit = Infinity) {
  const normalizedQuery = normalizeSearchValue(query).trim();
  if (!normalizedQuery) return [];

  const matches = hotels.filter((hotel) =>
    [hotel.name, hotel.city, hotel.area].some((value) =>
      normalizeSearchValue(value).includes(normalizedQuery)));

  return matches.slice(0, limit);
}
