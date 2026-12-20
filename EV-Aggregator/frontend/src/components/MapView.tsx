import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet.markercluster';
import { ChargingStation } from '../types';

export type Place = {
  lat: number;
  lon: number;
  label: string;
  area?: string;
  city?: string;
  state?: string;
  precision?: string;
};
export type Road = { path: [number, number][]; metres: number; seconds: number; steps: string[] };
export const home: Place = { lat: 14.4644, lon: 75.9218, label: 'Davanagere' };
export const point = (p: Place): [number, number] => [p.lat, p.lon];
type Props = {
  stations: ChargingStation[];
  center: Place;
  radiusKm?: number;
  start?: Place;
  end?: Place;
  route?: Road;
  host?: boolean;
  onSelectStation?: (s: ChargingStation) => void;
  onRoute?: (s: ChargingStation) => void;
  pick?: 'start' | 'end';
  onPick?: (p: Place, key: 'start' | 'end') => void;
};

export function MapView(props: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const actions = useRef(props);
  actions.current = props;
  const { stations, center, radiusKm, start, end, route, host, pick } = props;
  useEffect(() => {
    const m = L.map(container.current!).setView(point(center), 13);
    map.current = m;
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      maxZoom: 19,
    }).addTo(m);
    const observer = new ResizeObserver(() => m.invalidateSize());
    observer.observe(container.current!);
    m.on('click', (e: L.LeafletMouseEvent) => {
      const target = actions.current.pick;
      if (target) actions.current.onPick?.(pin(e.latlng), target);
    });
    return () => {
      observer.disconnect();
      m.remove();
      map.current = null;
    };
  }, []);
  useEffect(() => {
    const m = map.current!;
    if (route) m.fitBounds(L.latLngBounds(route.path), { padding: [32, 32], maxZoom: 17 });
    else m.setView(point(center), center === home ? 12 : 15);
  }, [center, route]);
  useEffect(() => {
    const m = map.current!;
    const layers = L.layerGroup().addTo(m);
    if (radiusKm)
      L.circle(point(center), {
        radius: radiusKm * 1000,
        color: '#059669',
        weight: 1,
        fillOpacity: 0.04,
      }).addTo(layers);
    if (!start && !end && !host) L.circleMarker(point(center), { radius: 6, fillOpacity: 0.9 }).addTo(layers);
    if (route) {
      L.polyline(route.path, { color: '#fff', opacity: 0.95, weight: 9 }).addTo(layers);
      L.polyline(route.path, { color: '#2563eb', weight: 5 }).addTo(layers);
    }
    for (const key of ['start', 'end'] as const) {
      const p = key === 'start' ? start : end;
      if (!p) continue;
      const icon = L.divIcon({
        className: 'ev-trip-pin ' + key,
        html: host ? '⚡' : key === 'start' ? 'A' : 'B',
        iconSize: [32, 32],
        iconAnchor: [16, 16],
      });
      const marker = L.marker(point(p), {
        draggable: true,
        icon,
        title: p.label,
        zIndexOffset: 500,
      }).addTo(layers);
      marker.on('dragend', () => actions.current.onPick?.(pin(marker.getLatLng()), key));
    }
    return () => {
      layers.remove();
    };
  }, [start, end, route, center, radiusKm, host]);
  useEffect(() => {
    const m = map.current!;
    const group = (L as any).markerClusterGroup?.() || L.layerGroup();
    for (const s of stations) {
      const color =
        s.availability_status === 'available'
          ? '#047857'
          : s.availability_status === 'busy'
            ? '#b45309'
            : '#b91c1c';
      const icon = L.divIcon({
        className: 'ev-station-icon',
        html: '<span style="background:' + color + '">' + (s.is_demo_sample ? 'D' : '⚡') + '</span>',
        iconSize: [28, 28],
      });
      const box = document.createElement('div');
      box.style.minWidth = '185px';
      const add = (kind: string, value: string) => {
        const el = document.createElement(kind);
        el.textContent = value;
        box.appendChild(el);
        return el;
      };
      add('strong', s.name);
      const badge = add(
        'div',
        s.is_demo_sample ? 'Demo Station' : s.host_verified ? 'Verified Host' : 'Unverified Host',
      );
      badge.style.color = s.is_demo_sample ? '#92400e' : s.host_verified ? '#047857' : '#475569';
      badge.style.fontWeight = '700';
      add('div', [s.approx_area, s.city].join(', '));
      add(
        'div',
        '₹' +
          Number(s.price_per_kwh).toFixed(2) +
          '/kWh · ' +
          s.power_rating_kw +
          ' kW · ' +
          s.availability_status,
      );
      if (s.address_masked) add('div', 'Approximate area until approved');
      const button = (text: string, action: () => void) => {
        const b = add('button', text) as HTMLButtonElement;
        b.type = 'button';
        b.className = 'ev-map-action';
        b.onclick = action;
      };
      if (s.availability_status === 'available')
        button('Book slot', () => actions.current.onSelectStation?.(s));
      button(s.address_masked ? 'Route to area' : 'Route', () => {
        m.closePopup();
        actions.current.onRoute?.(s);
      });
      group.addLayer(
        L.marker([s.latitude, s.longitude], {
          icon,
          title: (s.is_demo_sample ? 'Demo Station · ' : '') + s.name,
        }).bindPopup(box),
      );
    }
    group.addTo(m);
    return () => {
      m.removeLayer(group);
    };
  }, [stations]);
  return (
    <div
      ref={container}
      aria-label="Interactive charging map"
      className={
        'relative z-0 overflow-hidden rounded-2xl border border-emerald-800/30 ' +
        (host ? 'h-72' : 'h-[440px]') +
        (pick ? ' ev-picking' : '')
      }
    />
  );
}

function pin(coord: L.LatLng): Place {
  return { lat: coord.lat, lon: coord.lng, label: coord.lat.toFixed(5) + ', ' + coord.lng.toFixed(5) };
}
