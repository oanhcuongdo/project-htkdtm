// Bản đồ khách sạn Việt Nam: bản đồ thật hoặc giản lược, màu theo giá/số lượng,
// bấm vào điểm đến để xem khách sạn, bấm vào khách sạn để xem vị trí trên Google Maps.
// Người phụ trách: Trịnh Thị Vân.
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ExternalLink, Navigation, Play, Square } from 'lucide-react';
import { useHotelData } from '../data/HotelDataProvider';
import { VIETNAM_OUTLINE } from '../data/vietnamOutline';
import {
  ARCHIPELAGOS, LABEL_SIDE, MAP_HEIGHT, MAP_WIDTH, buildCityStats, buildScale, googleMapsLinks, levelOf, outlinePath, placeMarkers, project,
} from '../services/vietnamMap';
import { parseCommand, resolveCommand } from '../services/mapVoice';
import MapVoice from './MapVoice';
import RealMap from './RealMap';
import './hotelMap.css';

const COLORS = ['#cddcfb', '#9cbaf7', '#6a94f0', '#3268e9', '#1c3f99'];
const VIEWS = { street: 'Bản đồ', satellite: 'Vệ tinh', simple: 'Giản lược' };
const TOUR_STOPS = 6;
const TOUR_SECONDS = 5;
const LAND = outlinePath(VIETNAM_OUTLINE);
const million = (value) => `${(value / 1e6).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} tr`;
const METRICS = {
  price: { label: 'Giá phòng', legend: 'Giá trung bình mỗi đêm', format: million },
  count: { label: 'Số khách sạn', legend: 'Số khách sạn', format: (value) => String(value) },
};
const percent = (value) => (Number.isFinite(value) ? `${value.toLocaleString('vi-VN', { maximumFractionDigits: 1 })}%` : 'Chưa có');
const show = (metric, value) => (Number.isFinite(value) ? METRICS[metric].format(value) : 'Chưa có');
const colorIndex = (level, total) => (total <= 1 ? COLORS.length - 1 : Math.round((level * (COLORS.length - 1)) / (total - 1)));

export default function HotelMapPage() {
  const { hotels, priceRecords, performanceRecords } = useHotelData();
  const [metric, setMetric] = useState('price');
  const [stars, setStars] = useState('all');
  const [selectedName, setSelectedName] = useState(null);
  const [hovered, setHovered] = useState(null);
  const [view, setView] = useState('street');
  const [offline, setOffline] = useState(false);
  const [hotelId, setHotelId] = useState(null);
  const [tourIndex, setTourIndex] = useState(null); // null: không trình chiếu

  const starOptions = useMemo(() => [...new Set(hotels.map((hotel) => hotel.stars).filter(Boolean))].sort((a, b) => b - a), [hotels]);
  const cities = useMemo(
    () => buildCityStats(hotels.filter((hotel) => stars === 'all' || hotel.stars === Number(stars)), priceRecords, performanceRecords),
    [hotels, priceRecords, performanceRecords, stars],
  );
  const markers = useMemo(() => placeMarkers(cities), [cities]);
  const limits = useMemo(() => buildScale(cities.map((city) => city[metric])), [cities, metric]);
  const selected = cities.find((city) => city.name === selectedName) || null;
  const missing = cities.filter((city) => !city.coords);
  const ranking = [...cities].filter((city) => Number.isFinite(city[metric])).sort((a, b) => b[metric] - a[metric]);
  const estimated = cities.reduce((sum, city) => sum + city.estimatedPrices, 0);
  const real = cities.reduce((sum, city) => sum + city.realPrices, 0);
  const tip = markers.find((marker) => marker.city.name === hovered);
  const realMarkers = useMemo(() => markers.map(({ city }) => {
    const level = levelOf(city[metric], limits);
    const index = colorIndex(level, limits.length);
    return {
      city,
      color: level < 0 ? '#c5ccd6' : COLORS[index],
      dark: level >= 0 && index >= 2,
      title: `${city.name}: ${city.count} khách sạn, ${METRICS[metric].legend.toLowerCase()} ${show(metric, city[metric])}`,
    };
  }), [markers, metric, limits]);
  const hotel = selected?.hotels.find((item) => item.id === hotelId) || null;
  const maps = hotel && googleMapsLinks(hotel.name, selected.name);
  const choose = useCallback((name) => {
    setTourIndex(null);
    setHotelId(null);
    setSelectedName((current) => (current === name ? null : name));
  }, []);
  // Lệnh nói hoặc gõ: thực hiện trên bản đồ và trả về câu trả lời để hiện/đọc
  function handleCommand(text) {
    const parsed = parseCommand(text);
    let command = resolveCommand(parsed, cities);
    const allCities = buildCityStats(hotels, priceRecords, performanceRecords);
    if (parsed.type === 'city' && command.type === 'none') { // bị bộ lọc hạng sao che mất: bỏ lọc rồi tìm lại
      command = resolveCommand(parsed, allCities);
      if (command.type === 'city') setStars('all');
    }
    if (['city', 'all', 'stop', 'stars'].includes(command.type)) setTourIndex(null);
    if (['city', 'all', 'stars'].includes(command.type)) {
      setHotelId(null);
      setSelectedName(command.type === 'city' ? command.name : null);
    }
    if (command.type === 'all') setStars('all');
    if (command.type === 'tour') setTourIndex(0);
    if (command.type === 'view') { setOffline(false); setView(command.value); }
    if (command.type === 'stars') {
      const count = hotels.filter((item) => item.stars === command.value).length;
      if (!count) return `Không có khách sạn ${command.value} sao trong hệ thống.`;
      setStars(String(command.value));
      return `Có ${count} khách sạn ${command.value} sao.`;
    }
    if (command.type === 'all') return resolveCommand(command, allCities).reply;
    return command.reply;
  }
  const goOffline = useCallback(() => { setOffline(true); setView('simple'); }, []);

  // Trình chiếu: lần lượt bay tới các điểm đến đứng đầu bảng xếp hạng
  const tourStops = ranking.filter((city) => city.coords).slice(0, TOUR_STOPS);
  const tourName = tourIndex === null ? null : tourStops[tourIndex]?.name;
  useEffect(() => {
    if (tourIndex === null) return undefined;
    setHotelId(null);
    setSelectedName(tourName || null);
    if (!tourName) { setTourIndex(null); return undefined; }
    const timer = window.setTimeout(() => setTourIndex((index) => (index === null ? null : index + 1)), TOUR_SECONDS * 1000);
    return () => window.clearTimeout(timer);
  }, [tourIndex, tourName]);

  return <>
    <div className="page-heading"><div><div className="eyebrow">BẢN ĐỒ THỊ TRƯỜNG</div><h1>Bản đồ khách sạn Việt Nam</h1><p>Bấm vào điểm đến để xem khách sạn, bấm vào khách sạn để xem vị trí trên Google Maps.</p></div></div>
    <div className="map-controls">
      <div className="segmented-toggle" role="group" aria-label="Chỉ số tô màu">
        {Object.entries(METRICS).map(([key, item]) => <button type="button" key={key} aria-pressed={metric === key} className={metric === key ? 'active' : ''} onClick={() => setMetric(key)}>{item.label}</button>)}
      </div>
      <div className="segmented-toggle" role="group" aria-label="Kiểu bản đồ">
        {Object.entries(VIEWS).map(([key, label]) => <button type="button" key={key} aria-pressed={view === key} className={view === key ? 'active' : ''} onClick={() => { setOffline(false); setView(key); }}>{label}</button>)}
      </div>
      <label>Hạng sao <select value={stars} onChange={(event) => setStars(event.target.value)}><option value="all">Tất cả</option>{starOptions.map((value) => <option key={value} value={value}>{value} sao</option>)}</select></label>
      <button type="button" className="button button-primary" disabled={!tourStops.length} onClick={() => setTourIndex(tourIndex === null ? 0 : null)}>
        {tourIndex === null ? <><Play size={14} />Trình chiếu top {tourStops.length}</> : <><Square size={13} />Dừng ({tourIndex + 1}/{tourStops.length})</>}
      </button>
    </div>
    <MapVoice onCommand={handleCommand} />
    {offline && <div className="map-offline" role="status">Không tải được bản đồ nền, đã chuyển sang bản giản lược. Kiểm tra mạng rồi chọn lại “Bản đồ”.</div>}
    <div className="map-layout">
      <section className="panel map-panel">
        {view !== 'simple' ? <RealMap markers={realMarkers} base={view} selectedName={selectedName} onSelect={choose} onOffline={goOffline} /> : <div className="map-stage">
        <svg viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`} role="group" aria-label={`Bản đồ Việt Nam, màu theo ${METRICS[metric].legend.toLowerCase()}`}>
          <path className="map-land" d={LAND} />
          {ARCHIPELAGOS.map(({ name, coords }) => {
            const [x, y] = project(coords);
            return <g key={name} className="map-islands">
              {[[-9, -4], [-2, 3], [5, -5], [9, 2], [1, -9]].map(([dx, dy]) => <circle key={`${dx}${dy}`} cx={x + dx} cy={y + dy} r="1.8" />)}
              <text x={x} y={y + 18}>{name}</text>
            </g>;
          })}
          {markers.filter((m) => Math.hypot(m.x - m.ax, m.y - m.ay) > 4).map((m) => <g key={m.city.name} className="map-leader"><line x1={m.ax} y1={m.ay} x2={m.x} y2={m.y} /><circle cx={m.ax} cy={m.ay} r="1.8" /></g>)}
          {markers.map(({ city, x, y, r }) => {
            const level = levelOf(city[metric], limits);
            const index = colorIndex(level, limits.length);
            return <g
              key={city.name}
              className={`map-marker ${selectedName === city.name ? 'selected' : ''}`}
              role="button"
              tabIndex={0}
              aria-pressed={selectedName === city.name}
              aria-label={`${city.name}: ${city.count} khách sạn, ${METRICS[metric].legend.toLowerCase()} ${show(metric, city[metric])}`}
              onClick={() => choose(city.name)}
              onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); choose(city.name); } }}
              onMouseEnter={() => setHovered(city.name)}
              onMouseLeave={() => setHovered(null)}
              onFocus={() => setHovered(city.name)}
              onBlur={() => setHovered(null)}
            >
              <circle cx={x} cy={y} r={r} style={{ fill: level < 0 ? '#c5ccd6' : COLORS[index] }} />
              <text x={x} y={y + 3.5} className={level >= 0 && index >= 2 ? 'on-dark' : ''}>{city.count}</text>
              {LABEL_SIDE[city.name] && <text className="map-name" x={LABEL_SIDE[city.name] === 'left' ? x - r - 5 : x + r + 5} y={y + 4} style={{ textAnchor: LABEL_SIDE[city.name] === 'left' ? 'end' : 'start' }}>{city.name}</text>}
            </g>;
          })}
        </svg>
        {tip && <div className={`map-tooltip ${tip.y < 110 ? 'below' : ''}`} style={{ left: `${(tip.x / MAP_WIDTH) * 100}%`, top: `${((tip.y + (tip.y < 110 ? tip.r : -tip.r)) / MAP_HEIGHT) * 100}%` }}>
          <b>{tip.city.name}</b><span>{tip.city.count} khách sạn</span><span>Giá TB: {show('price', tip.city.price)}</span><span>Công suất: {percent(tip.city.occupancy)}</span>
        </div>}
        </div>}
        <div className="map-legend">
          <b>{METRICS[metric].legend}</b>
          {limits.map((limit, i) => {
            const from = METRICS[metric].format(i ? limits[i - 1] : Math.min(...ranking.map((city) => city[metric])));
            const to = METRICS[metric].format(limit);
            return <span key={limit}><i style={{ background: COLORS[colorIndex(i, limits.length)] }} />{metric === 'count' ? (i && limit - limits[i - 1] > 1 ? `${limits[i - 1] + 1}–${to}` : to) : from === to ? to : `${i ? 'trên ' : ''}${from} – ${to}`}</span>;
          })}
          <small>Số trong vòng tròn là số khách sạn.</small>
        </div>
      </section>
      <section className="panel map-detail" aria-live="polite">
        {selected ? <>
          <div className="panel-heading"><div><h2>{selected.name}</h2><p>{selected.count} khách sạn</p></div><button type="button" className="button button-outline" onClick={() => choose(selected.name)}>Xem tất cả</button></div>
          <div className="map-stats"><div><span>Giá trung bình</span><b>{show('price', selected.price)}</b></div><div><span>Công suất (ước tính)</span><b>{percent(selected.occupancy)}</b></div></div>
          {hotel && <div className="map-hotel">
            <iframe key={hotel.id} title={`Vị trí ${hotel.name} trên Google Maps`} src={maps.embed} loading="lazy" referrerPolicy="no-referrer-when-downgrade" allowFullScreen />
            <div className="map-hotel-actions">
              <Link className="button button-primary" to={`/hotels/${hotel.id}`}>Xem phân tích</Link>
              <a className="button button-outline" href={maps.open} target="_blank" rel="noreferrer"><ExternalLink size={13} />Google Maps</a>
              <a className="button button-outline" href={maps.directions} target="_blank" rel="noreferrer"><Navigation size={13} />Chỉ đường</a>
            </div>
          </div>}
          <ul className="map-list">{selected.hotels.map((item) => <li key={item.id}><button type="button" aria-pressed={item.id === hotelId} className={item.id === hotelId ? 'active' : ''} onClick={() => { setTourIndex(null); setHotelId(item.id === hotelId ? null : item.id); }}>
            <span><b>{item.name}</b><small>{item.stars ? `${item.stars} sao · ` : ''}{item.realPrices} giá có nguồn, {item.estimatedPrices} ước tính</small></span><strong>{show('price', item.price)}</strong>
          </button></li>)}</ul>
        </> : <>
          <div className="panel-heading"><div><h2>Xếp hạng điểm đến</h2><p>{METRICS[metric].legend}, từ cao đến thấp</p></div></div>
          {ranking.length ? <ol className="map-list">{ranking.map((city, i) => <li key={city.name}><button type="button" onClick={() => choose(city.name)}>
            <span><b>{i + 1}. {city.name}</b><small>{city.count} khách sạn</small></span><strong>{show(metric, city[metric])}</strong>
          </button></li>)}</ol> : <div className="empty-state">Chưa có dữ liệu để hiển thị.</div>}
        </>}
      </section>
    </div>
    <p className="map-note">
      Giá tính từ {real.toLocaleString('vi-VN')} giá có nguồn thu thập và {estimated.toLocaleString('vi-VN')} giá ước tính. Công suất là số liệu ước tính.
      {' '}Vòng tròn đặt ở trung tâm điểm đến; vị trí từng khách sạn xem trên Google Maps.
      {missing.length > 0 && ` Chưa có tọa độ: ${missing.map((city) => city.name).join(', ')}.`}
    </p>
  </>;
}
