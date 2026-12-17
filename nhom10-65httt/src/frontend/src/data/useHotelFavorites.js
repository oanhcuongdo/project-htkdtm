import { useEffect, useState } from 'react';
import {
  getFavoriteStorageKey,
  readFavoriteHotelIds,
  toggleFavoriteHotelId,
  writeFavoriteHotelIds,
} from '../services/hotelFavorites';

export function useHotelFavorites(userId) {
  const storageKey = getFavoriteStorageKey(userId);
  const [storedFavorites, setStoredFavorites] = useState({
    storageKey: null,
    ids: [],
    error: null,
  });

  useEffect(() => {
    if (!storageKey) {
      setStoredFavorites({ storageKey: null, ids: [], error: null });
      return;
    }

    try {
      setStoredFavorites({
        storageKey,
        ids: readFavoriteHotelIds(window.localStorage, userId),
        error: null,
      });
    } catch (error) {
      setStoredFavorites({
        storageKey,
        ids: [],
        error: `Không thể tải danh sách yêu thích: ${error.message}`,
      });
    }
  }, [storageKey, userId]);

  useEffect(() => {
    if (!storageKey || storedFavorites.storageKey !== storageKey || storedFavorites.error) return;

    try {
      writeFavoriteHotelIds(window.localStorage, userId, storedFavorites.ids);
    } catch (error) {
      setStoredFavorites((current) => current.storageKey === storageKey
        ? { ...current, error: `Không thể lưu danh sách yêu thích: ${error.message}` }
        : current);
    }
  }, [storageKey, storedFavorites, userId]);

  const toggleFavorite = (hotelId) => {
    setStoredFavorites((current) => current.storageKey === storageKey && !current.error
      ? { ...current, ids: toggleFavoriteHotelId(current.ids, hotelId) }
      : current);
  };

  return {
    favoriteHotelIds: storedFavorites.storageKey === storageKey ? storedFavorites.ids : [],
    favoriteError: storedFavorites.storageKey === storageKey ? storedFavorites.error : null,
    toggleFavorite,
  };
}
