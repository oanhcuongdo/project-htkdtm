import { useEffect, useState } from 'react';
import { Bell, CheckCheck, ExternalLink } from 'lucide-react';
import { useQueries, useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { fetchSearchNotifications } from '../../services/notificationService';
import { fetchWishlist } from '../../services/interactionService';
import { fetchListingDetail } from '../../services/listingService';

export function SearchAlertsButton({ sessionId, userId }) {
  const navigate = useNavigate();
  const storageKey = `smartrent_notifications_${userId || sessionId}`;
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState(() => {
    try { return JSON.parse(localStorage.getItem(storageKey) || '[]'); } catch { return []; }
  });
  const query = useQuery({
    queryKey: ['search-notifications', sessionId, userId],
    queryFn: () => fetchSearchNotifications(sessionId),
    refetchInterval: 5 * 60 * 1000,
    refetchIntervalInBackground: false,
  });
  const guestWishlist = useQuery({
    queryKey: ['guest-price-alert-wishlist', sessionId],
    queryFn: () => fetchWishlist(sessionId),
    enabled: !userId,
    refetchInterval: 5 * 60 * 1000,
    refetchIntervalInBackground: false,
  });
  const guestPriceQueries = useQueries({ queries: (guestWishlist.data || []).map((item) => ({
    queryKey: ['guest-price-alert-listing', item.fact_id],
    queryFn: () => fetchListingDetail(item.fact_id),
    refetchInterval: 5 * 60 * 1000,
    refetchIntervalInBackground: false,
  })) });
  const guestPriceSignature = guestPriceQueries.map((item) => `${item.data?.fact_id || ''}:${item.data?.price ?? ''}`).join('|');

  useEffect(() => {
    try { setNotifications(JSON.parse(localStorage.getItem(storageKey) || '[]')); } catch { setNotifications([]); }
  }, [storageKey]);

  useEffect(() => {
    if (!query.data?.length) return;
    setNotifications((current) => {
      const known = new Map(current.map((item) => [item.id, item]));
      for (const item of query.data) if (!known.has(item.id)) known.set(item.id, { ...item, read: false });
      const next = [...known.values()].slice(-50).reverse();
      try { localStorage.setItem(storageKey, JSON.stringify(next)); } catch { /* Notifications still show in this page. */ }
      return next;
    });
  }, [query.data, storageKey]);

  useEffect(() => {
    if (userId || !guestWishlist.data) return;
    const priceKey = `smartrent_price_alerts_${sessionId}`;
    let lastPrices = {};
    try { lastPrices = JSON.parse(localStorage.getItem(priceKey) || '{}'); } catch { lastPrices = {}; }
    const currentIds = new Set();
    const found = [];
    guestPriceQueries.forEach((result, index) => {
      const item = guestWishlist.data[index];
      const current = result.data;
      if (!item || !current || !Number.isFinite(Number(current.price))) return;
      currentIds.add(item.fact_id);
      const currentPrice = Number(current.price);
      const previous = lastPrices[item.fact_id] ?? Number(item.saved_price ?? item.price);
      if (Number.isFinite(previous) && previous !== currentPrice) {
        found.push({
          id: `guest-price:${item.fact_id}:${previous}:${currentPrice}`,
          kind: 'price_change',
          title: 'Giá phòng yêu thích đã thay đổi',
          message: `${current.title || item.title}: ${previous.toLocaleString('vi-VN')} → ${currentPrice.toLocaleString('vi-VN')} đ/tháng`,
          fact_id: item.fact_id,
          created_at: new Date().toISOString(),
          read: false,
        });
      }
      lastPrices[item.fact_id] = currentPrice;
    });
    lastPrices = Object.fromEntries(Object.entries(lastPrices).filter(([factId]) => currentIds.has(factId)));
    try { localStorage.setItem(priceKey, JSON.stringify(lastPrices)); } catch { /* Ignore unavailable storage. */ }
    if (found.length) {
      setNotifications((current) => {
        const known = new Map(current.map((item) => [item.id, item]));
        for (const item of found) if (!known.has(item.id)) known.set(item.id, item);
        const next = [...known.values()].slice(-50).reverse();
        try { localStorage.setItem(storageKey, JSON.stringify(next)); } catch { /* Notifications still show in this page. */ }
        return next;
      });
    }
  }, [userId, sessionId, storageKey, guestWishlist.data, guestPriceSignature]);

  const unreadCount = notifications.filter((item) => !item.read).length;
  const markAllRead = () => {
    setNotifications((current) => {
      const next = current.map((item) => ({ ...item, read: true }));
      try { localStorage.setItem(storageKey, JSON.stringify(next)); } catch { /* Ignore unavailable storage. */ }
      return next;
    });
  };

  return <div className="relative">
    <button type="button" aria-label={`Thông báo${unreadCount ? `, ${unreadCount} chưa đọc` : ''}`} aria-expanded={open} onClick={() => setOpen((value) => !value)} className="relative inline-flex h-10 w-10 items-center justify-center rounded-xl border border-slate-200 bg-white text-[#134E4A] hover:bg-teal-50">
      <Bell className="h-4 w-4" />{unreadCount > 0 && <span className="absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">{unreadCount > 9 ? '9+' : unreadCount}</span>}
    </button>
    {open && <section className="absolute right-0 top-12 z-50 w-[min(22rem,calc(100vw-2rem))] rounded-2xl border border-slate-200 bg-white p-3 shadow-xl">
      <div className="mb-2 flex items-center justify-between gap-2"><h2 className="text-sm font-bold text-[#134E4A]">Thông báo tìm kiếm</h2><button type="button" onClick={markAllRead} disabled={!unreadCount} className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-800 disabled:opacity-40"><CheckCheck className="h-3.5 w-3.5" /> Đã đọc hết</button></div>
      {query.isError && <p className="mb-2 rounded-lg bg-amber-50 p-2 text-xs text-amber-900">Chưa lấy được thông báo mới. Các thông báo đã lưu vẫn hiển thị.</p>}
      {notifications.length === 0 ? <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500">Thêm phòng vào Wishlist để theo dõi thay đổi giá.</p> : <ul className="max-h-[65vh] space-y-1 overflow-y-auto">{notifications.map((item) => <li key={item.id}><button type="button" onClick={() => { if (item.fact_id) navigate(`/listings/${item.fact_id}`); setOpen(false); setNotifications((current) => { const next = current.map((entry) => entry.id === item.id ? { ...entry, read: true } : entry); try { localStorage.setItem(storageKey, JSON.stringify(next)); } catch {} return next; }); }} className={`w-full rounded-xl p-2.5 text-left hover:bg-teal-50 ${item.read ? 'bg-white' : 'bg-teal-50/70'}`}><span className="block text-xs font-bold text-slate-800">{item.title}</span><span className="mt-0.5 block text-xs leading-5 text-slate-600">{item.message}</span>{item.fact_id && <span className="mt-1 inline-flex items-center gap-1 text-[10px] font-semibold text-teal-800">Mở tin <ExternalLink className="h-3 w-3" /></span>}</button></li>)}</ul>}
    </section>}
  </div>;
}
