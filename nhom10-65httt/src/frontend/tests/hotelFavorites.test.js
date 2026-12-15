import test from 'node:test';
import assert from 'node:assert/strict';
import {
  getFavoriteStorageKey,
  readFavoriteHotelIds,
  toggleFavoriteHotelId,
  writeFavoriteHotelIds,
} from '../src/services/hotelFavorites.js';

function createStorage(values = {}) {
  const stored = new Map(Object.entries(values));
  return {
    getItem(key) {
      return stored.has(key) ? stored.get(key) : null;
    },
    setItem(key, value) {
      stored.set(key, value);
    },
  };
}

test('favorites are isolated by user and normalized to unique string IDs', () => {
  const storage = createStorage();
  writeFavoriteHotelIds(storage, 'user-1', [3, '3', 7]);
  writeFavoriteHotelIds(storage, 'user-2', [11]);

  assert.deepEqual(readFavoriteHotelIds(storage, 'user-1'), ['3', '7']);
  assert.deepEqual(readFavoriteHotelIds(storage, 'user-2'), ['11']);
  assert.equal(getFavoriteStorageKey(null), null);
});

test('toggling adds or removes only the selected hotel', () => {
  assert.deepEqual(toggleFavoriteHotelId(['3'], 7), ['3', '7']);
  assert.deepEqual(toggleFavoriteHotelId(['3', '7'], 3), ['7']);
});

test('invalid saved favorites are reported instead of silently accepted', () => {
  const storage = createStorage({ 'hotel-bi:favorites:user-1': '{"hotel":3}' });

  assert.throws(
    () => readFavoriteHotelIds(storage, 'user-1'),
    /không hợp lệ/i,
  );
});
