import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { months } from '../data';
import { isSupabaseConfigured, supabase } from '../services/supabase';

const HotelDataContext = createContext(null);

function mapPriceRecord(record) {
  const capturedAt = record.captured_at || record.created_at;
  const parsedCapturedDate = capturedAt ? new Date(capturedAt) : null;
  const capturedDate = parsedCapturedDate && Number.isFinite(parsedCapturedDate.getTime())
    ? parsedCapturedDate
    : null;
  const hotel = record.hotels || {};

  return {
    id: record.id,
    hotelId: record.hotel_id,
    hotel: hotel.name || 'Khách sạn không xác định',
    city: hotel.city || '',
    area: hotel.area || '',
    stars: hotel.stars || 0,
    roomType: record.room_type,
    price: Number(record.price),
    currency: record.currency || 'VND',
    month: capturedDate ? months[capturedDate.getMonth()] : '',
    monthIndex: capturedDate ? capturedDate.getMonth() : null,
    date: capturedDate ? capturedDate.toISOString().slice(0, 10) : '',
    capturedAt,
    stayDate: record.stay_date,
    source: record.source_name,
    sourceUrl: record.source_url,
  };
}

export function HotelDataProvider({ children }) {
  const [reloadVersion, setReloadVersion] = useState(0);
  const [state, setState] = useState(() => isSupabaseConfigured
    ? { hotels: [], priceRecords: [], performanceRecords: [], source: 'supabase', loading: true, error: null }
    : { hotels: [], priceRecords: [], performanceRecords: [], source: 'unconfigured', loading: false, error: null });

  const refresh = useCallback(() => setReloadVersion((version) => version + 1), []);

  useEffect(() => {
    if (!isSupabaseConfigured) {
      setState({ hotels: [], priceRecords: [], performanceRecords: [], source: 'unconfigured', loading: false, error: null });
      return undefined;
    }

    let active = true;
    setState((current) => ({ ...current, loading: true, error: null }));

    async function loadData() {
      const [hotelResult, priceResult, performanceResult] = await Promise.all([
        supabase
          .from('hotels')
          .select('id, name, city, area, stars, rating, rating_source_url, image_url, room_types, estimated_fields')
          .order('name'),
        supabase
          .from('room_price_snapshots')
          .select('id, hotel_id, room_type, price, currency, stay_date, captured_at, source_name, source_url, hotels(name, city, area, stars)')
          .order('captured_at', { ascending: false })
          .limit(5000),
        supabase
          .from('hotel_monthly_performance')
          .select('id, hotel_id, report_month, rooms_available, rooms_sold, room_revenue, source_name, hotels(name, city)')
          .order('report_month', { ascending: true })
          .limit(5000),
      ]);

      const error = hotelResult.error || priceResult.error || performanceResult.error;
      if (error) throw error;

      const prices = (priceResult.data || []).map(mapPriceRecord);
      const performanceRecords = (performanceResult.data || []).map((record) => ({
        id: record.id,
        hotelId: record.hotel_id,
        hotel: record.hotels?.name || 'Khách sạn không xác định',
        city: record.hotels?.city || '',
        month: record.report_month,
        roomsAvailable: Number(record.rooms_available),
        roomsSold: Number(record.rooms_sold),
        roomRevenue: Number(record.room_revenue),
        source: record.source_name,
      }));
      const priceTotals = new Map();
      const priceRooms = new Map();

      prices.forEach((price) => {
        priceTotals.set(price.hotelId, (priceTotals.get(price.hotelId) || 0) + price.price);
        const rooms = priceRooms.get(price.hotelId) || new Set();
        rooms.add(price.roomType);
        priceRooms.set(price.hotelId, rooms);
      });

      const countByHotel = new Map();
      prices.forEach((price) => countByHotel.set(price.hotelId, (countByHotel.get(price.hotelId) || 0) + 1));

      const loadedHotels = (hotelResult.data || []).map((hotel) => {
        const roomTypes = hotel.room_types?.length
          ? hotel.room_types
          : [...(priceRooms.get(hotel.id) || [])];
        const observations = countByHotel.get(hotel.id) || 0;

        return {
          id: hotel.id,
          name: hotel.name,
          city: hotel.city,
          area: hotel.area || '',
          stars: hotel.stars ?? 0,
          rating: hotel.rating === null || hotel.rating === undefined
            ? null
            : Number(hotel.rating),
          ratingSourceUrl: hotel.rating_source_url || null,
          imageUrl: hotel.image_url || null,
          roomTypes,
          estimatedFields: hotel.estimated_fields || [],
          base: observations ? Math.round(priceTotals.get(hotel.id) / observations) : 0,
          isLive: true,
        };
      });

      if (active) {
        setState({ hotels: loadedHotels, priceRecords: prices, performanceRecords, source: 'supabase', loading: false, error: null });
      }
    }

    loadData().catch((error) => {
      if (active) {
        setState((current) => ({
          ...current,
          source: 'supabase',
          loading: false,
          error: error.message || 'Không thể tải dữ liệu từ Supabase.',
        }));
      }
    });

    return () => { active = false; };
  }, [reloadVersion]);

  const roomTypes = useMemo(() => {
    return [...new Set(state.priceRecords.map((record) => record.roomType))].sort();
  }, [state.priceRecords]);
  const cities = useMemo(() => {
    return [...new Set(state.hotels.map((hotel) => hotel.city))].sort();
  }, [state.hotels]);

  return (
    <HotelDataContext.Provider value={{ ...state, cities, roomTypes, refresh }}>
      {children}
    </HotelDataContext.Provider>
  );
}

export function useHotelData() {
  const context = useContext(HotelDataContext);
  if (!context) throw new Error('useHotelData must be used inside HotelDataProvider.');
  return context;
}
