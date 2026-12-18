const FAVORITES_KEY_PREFIX = 'hotel-bi:favorites:';

export function getFavoriteStorageKey(userId) {
  return userId ? `${FAVORITES_KEY_PREFIX}${userId}` : null;
}

export function readFavoriteHotelIds(storage, userId) {
  const key = getFavoriteStorageKey(userId);
  if (!key) return [];

  const storedValue = storage.getItem(key);
  if (storedValue === null) return [];

  const parsedValue = JSON.parse(storedValue);
  if (!Array.isArray(parsedValue)) {
    throw new Error('Danh sách khách sạn yêu thích không hợp lệ.');
  }

  return [...new Set(parsedValue
    .filter((id) => typeof id === 'string' || Number.isSafeInteger(id))
    .map(String)
    .filter(Boolean))];
}

export function writeFavoriteHotelIds(storage, userId, hotelIds) {
  const key = getFavoriteStorageKey(userId);
  if (!key) return;

  storage.setItem(key, JSON.stringify([...new Set(hotelIds.map(String))]));
}

export function toggleFavoriteHotelId(hotelIds, hotelId) {
  const normalizedId = String(hotelId);
  return hotelIds.includes(normalizedId)
    ? hotelIds.filter((id) => id !== normalizedId)
    : [...hotelIds, normalizedId];
}
