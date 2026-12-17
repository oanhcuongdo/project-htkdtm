// Bản đồ thật (Leaflet + OpenStreetMap / ảnh vệ tinh Esri), không cần API key.
// Người phụ trách: Trịnh Thị Vân.
import React, { useEffect, useRef, useState } from 'react';
import 'leaflet/dist/leaflet.css';
import { ARCHIPELAGOS, LABEL_SIDE, placeMarkers } from '../services/vietnamMap';

const BOUNDS = [[8, 102.2], [23.4, 114.6]];
const TILES = {
  street: {
    url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    options: { maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' },
  },
  satellite: {
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    options: { maxZoom: 18, attribution: 'Ảnh vệ tinh &copy; Esri, Maxar, Earthstar Geographics' },
  },
};
const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

/** markers: [{ city, color, dark, title }] */
export default function RealMap({ markers, base, selectedName, onSelect, onOffline }) {
  const boxRef = useRef(null);
  const mapRef = useRef(null); // { L, map, tiles, layer }
  const callbacks = useRef({});
  callbacks.current = { onSelect, onOffline };
  const [ready, setReady] = useState(false);
  const [zoom, setZoom] = useState(null);

  useEffect(() => {
    let active = true;
    let map;
    import('leaflet').then(({ default: L }) => {
      if (!active || !boxRef.current) return;
      map = L.map(boxRef.current, { zoomSnap: 0.25, minZoom: 4, scrollWheelZoom: true });
      map.fitBounds(BOUNDS);
      // Tên theo bản đồ hành chính Việt Nam
      ARCHIPELAGOS.forEach(({ name, coords: [lon, lat] }) => L.marker([lat, lon], {
        interactive: false, keyboard: false, icon: L.divIcon({ className: 'real-map-islands', html: name, iconSize: [130, 18] }),
      }).addTo(map));
      mapRef.current = { L, map, layer: L.layerGroup().addTo(map), tiles: null };
      map.on('zoomend', () => setZoom(map.getZoom()));
      setZoom(map.getZoom());
      setReady(true);
    }).catch(() => active && callbacks.current.onOffline());
    return () => { active = false; map?.stop(); map?.remove(); mapRef.current = null; };
  }, []);

  useEffect(() => {
    if (!ready) return;
    const { L, map } = mapRef.current;
    const tiles = L.tileLayer(TILES[base].url, TILES[base].options);
    let loaded = 0;
    let failed = 0;
    let stopped = false;
    tiles.on('tileload', () => { loaded += 1; });
    tiles.on('tileerror', () => { failed += 1; if (!stopped && !loaded && failed >= 4) callbacks.current.onOffline(); });
    tiles.addTo(map);
    return () => { stopped = true; if (mapRef.current) tiles.remove(); };
  }, [ready, base]);

  useEffect(() => {
    if (!ready || zoom === null) return;
    const { L, map, layer } = mapRef.current;
    layer.clearLayers();
    const byName = new Map(markers.map((marker) => [marker.city.name, marker]));
    const toPoint = ([lon, lat]) => { const point = map.project([lat, lon], zoom); return [point.x, point.y]; };
    placeMarkers(markers.map((marker) => marker.city), toPoint).forEach(({ city, x, y, r }) => {
      const { color, dark, title } = byName.get(city.name);
      const size = Math.round(r * 2);
      const element = document.createElement('div');
      element.className = `real-map-pin ${dark ? 'dark' : ''} ${city.name === selectedName ? 'selected' : ''}`;
      element.style.background = color;
      element.textContent = city.count;
      if (zoom >= 7.5 || LABEL_SIDE[city.name] || city.name === selectedName) {
        const label = document.createElement('span');
        label.textContent = city.name;
        if (LABEL_SIDE[city.name] === 'left') label.className = 'left';
        element.append(label);
      }
      L.marker(map.unproject([x, y], zoom), {
        title, alt: title, riseOnHover: true, zIndexOffset: city.name === selectedName ? 1000 : 0,
        icon: L.divIcon({ className: 'real-map-icon', html: element, iconSize: [size, size] }),
      }).on('click', () => callbacks.current.onSelect(city.name)).addTo(layer);
    });
  }, [ready, zoom, markers, selectedName]);

  // Chọn điểm đến: bay tới đó; bỏ chọn: về toàn cảnh
  useEffect(() => {
    if (!ready) return;
    const { map } = mapRef.current;
    const coords = markers.find((marker) => marker.city.name === selectedName)?.city.coords;
    const animate = !reducedMotion();
    if (coords) map.flyTo([coords[1], coords[0]], 10, { duration: 1.6, animate });
    else map.flyToBounds(BOUNDS, { duration: 1.2, animate });
  }, [ready, selectedName]); // eslint-disable-line react-hooks/exhaustive-deps

  return <div ref={boxRef} className="real-map" aria-label="Bản đồ thật các điểm đến" />;
}
