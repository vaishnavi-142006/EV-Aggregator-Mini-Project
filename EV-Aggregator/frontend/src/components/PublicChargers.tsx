import { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ExternalLink, MapPin, Navigation, RefreshCw } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import L from 'leaflet';
import { api, extractErrorMessage } from '../services/api';
import { home, Place, point } from './MapView';
import { PlaceField } from './Travel';

type PublicPoint = {
  id: string;
  name: string;
  source: 'Geoapify' | 'VDYUT';
  operator: string;
  address: string;
  lat: number;
  lon: number;
  distance_km: number;
  price: number | null;
  power: number | null;
  connector: string | null;
  hours: string;
  checked_at: string | null;
  free: number | null;
  total: number | null;
};
type SearchResponse = { stations: PublicPoint[]; warnings: string[]; directory_limit: number };
type Props = { center: Place; onCenter: (p: Place) => void; userId?: number };

function directions(p: PublicPoint) {
  return 'https://www.google.com/maps/dir/?api=1&destination=' + encodeURIComponent(p.lat + ',' + p.lon);
}

function fresh(p: PublicPoint, now: number) {
  if (!p.checked_at || p.free == null) return false;
  const age = now - Date.parse(p.checked_at);
  return age >= -60000 && age <= 180000;
}

function status(p: PublicPoint, now: number) {
  if (!fresh(p, now)) return 'Availability unknown';
  return (p.free || 0) > 0 ? p.free + ' of ' + p.total + ' ports free' : 'No free ports';
}

const field =
  'px-3 py-2.5 rounded-xl border border-emerald-800/30 dark:border-emerald-700/70 bg-white dark:bg-[#04140e] text-sm min-w-0';
const link = 'text-emerald-700 dark:text-emerald-300 font-semibold underline underline-offset-2';

function PublicMap({
  center,
  rows,
  select,
  picking,
}: {
  center: Place;
  rows: PublicPoint[];
  select: (p: Place) => void;
  picking: boolean;
}) {
  const div = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  useEffect(() => {
    const m = L.map(div.current!).setView(point(center), 12);
    map.current = m;
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      maxZoom: 19,
    }).addTo(m);
    const resize = new ResizeObserver(() => m.invalidateSize());
    resize.observe(div.current!);
    return () => {
      resize.disconnect();
      m.remove();
      map.current = null;
    };
  }, []);
  useEffect(() => {
    const m = map.current!;
    const pin = (e: L.LeafletMouseEvent) => {
      const { lat, lng } = e.latlng;
      select({ lat, lon: lng, label: lat.toFixed(5) + ', ' + lng.toFixed(5) });
    };
    if (picking) m.on('click', pin);
    return () => {
      m.off('click', pin);
    };
  }, [picking, select]);
  const previousBounds = useRef('');
  useEffect(() => {
    const m = map.current!;
    const layer = L.layerGroup().addTo(m);
    L.circleMarker(point(center), { radius: 7, fillOpacity: 1, color: '#1d4ed8' })
      .bindTooltip('Search centre')
      .addTo(layer);
    const bounds = L.latLngBounds([point(center)]);
    for (const p of rows) {
      const pos: L.LatLngTuple = [p.lat, p.lon];
      bounds.extend(pos);
      const info = document.createElement('div');
      const title = document.createElement('strong');
      title.textContent = p.name;
      const route = document.createElement('a');
      route.textContent = 'Directions ↗';
      route.href = directions(p);
      route.rel = 'noreferrer';
      route.target = '_blank';
      info.append(
        title,
        document.createElement('br'),
        p.source + ' · ' + p.distance_km.toFixed(2) + ' km',
        document.createElement('br'),
        route,
      );
      const icon = L.divIcon({
        className: 'ev-station-icon',
        html: '<span style="background:#0e7490">⚡</span>',
        iconSize: [28, 28],
      });
      L.marker(pos, { title: p.name, icon }).bindPopup(info).addTo(layer);
    }
    const key = bounds.toBBoxString();
    if (previousBounds.current !== key) {
      if (!rows.length) m.setView(point(center), 13);
      else m.fitBounds(bounds, { padding: [32, 32], maxZoom: 15 });
      previousBounds.current = key;
    }
    return () => {
      layer.remove();
    };
  }, [center, rows]);
  return (
    <div
      ref={div}
      aria-label="Public charging stations map"
      className={
        'relative z-0 h-72 overflow-hidden rounded-2xl border border-emerald-700/30 ' +
        (picking ? 'ev-picking' : '')
      }
    />
  );
}

export function PublicChargers({ center, onCenter, userId }: Props) {
  const [radius, setRadius] = useState(10);
  const [query, setQuery] = useState('');
  const [byPrice, setByPrice] = useState(false);
  const [available, setAvailable] = useState(false);
  const [picking, setPicking] = useState(false);
  const [showMap, setShowMap] = useState(false);
  const [now, setNow] = useState(Date.now);
  const filterClock = available ? now : 0;
  const [selected, setSelected] = useState<Place | undefined>(center);
  const [submitted, setSubmitted] = useState(false);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 15000);
    return () => window.clearInterval(timer);
  }, []);
  const choose = (p?: Place) => {
    setSelected(p);
    if (p) onCenter(p);
    setSubmitted(false);
    setPicking(false);
    setAvailable(false);
    setQuery('');
  };
  const search = useQuery({
    queryKey: ['public-chargers', userId, center.lat, center.lon, radius],
    queryFn: async ({ signal }) =>
      (
        await api.post<SearchResponse>(
          '/places/public-chargers',
          { lat: center.lat, lon: center.lon, radius_km: radius },
          { signal, timeout: 18000 },
        )
      ).data,
    enabled: false,
    retry: false,
    gcTime: 0,
  });
  const data = submitted && !search.isError && !search.isFetching ? search.data : undefined;
  const rows = useMemo(() => {
    const matches = (data?.stations || []).filter(
      (p) =>
        (!available || (fresh(p, filterClock) && !!p.free)) &&
        [p.name, p.operator, p.address].join(' ').toLowerCase().includes(query.trim().toLowerCase()),
    );
    if (byPrice)
      matches.sort((a, b) => (a.price ?? Infinity) - (b.price ?? Infinity) || a.distance_km - b.distance_km);
    return matches;
  }, [data, available, byPrice, query, filterClock]);
  if (!userId)
    return (
      <div className="border border-emerald-600/30 rounded-2xl p-5 space-y-3">
        <h2 className="font-bold">Find public chargers near you</h2>
        <p className="text-sm">
          Sign in to search by GPS, pin or place. You can check public networks with a driver account.
        </p>
        <Link className={link} to="/login?next=/user/chargers/public">
          Sign in to search
        </Link>
      </div>
    );
  const local = Math.abs(center.lat - home.lat) < 0.16 && Math.abs(center.lon - home.lon) < 0.16;
  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-emerald-700/30 bg-white dark:bg-[#072217] p-4 space-y-3">
        <div className="flex flex-col sm:flex-row gap-3 items-start">
          <div className="w-full min-w-0 flex-1">
            <PlaceField
              label="Search near"
              near={center}
              value={selected}
              select={choose}
              choose={() => {
                setPicking(true);
                setShowMap(true);
              }}
            />
          </div>
          <label className="text-xs font-semibold">
            Radius
            <select
              className={field + ' mt-1 block w-full'}
              value={radius}
              onChange={(e) => {
                setRadius(+e.target.value);
                setSubmitted(false);
              }}
            >
              {[1, 2, 5, 10, 25, 50, 100].map((k) => (
                <option key={k} value={k}>
                  {k} km
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            disabled={!selected || search.isFetching || picking}
            onClick={() => {
              setSubmitted(true);
              setNow(Date.now());
              void search.refetch();
            }}
            className="mt-0 sm:mt-5 flex items-center justify-center gap-2 w-full sm:w-auto py-3 px-4 rounded-xl text-sm bg-emerald-700 hover:bg-emerald-800 text-white font-semibold disabled:opacity-50"
          >
            {submitted ? <RefreshCw size={16} /> : <MapPin size={16} />}
            {search.isFetching ? 'Searching…' : submitted ? 'Refresh results' : 'Search public chargers'}
          </button>
        </div>
        <p className="text-xs text-slate-600 dark:text-slate-300">
          Use the GPS icon or choose a pin. Search sends the selected area to Geoapify. Distances are
          straight-line estimates. Confirm access and book directly with the operator.
        </p>
        <div className="flex items-center gap-3 justify-between flex-wrap text-sm">
          <button
            type="button"
            className={link}
            onClick={() => {
              setShowMap(!showMap);
              setPicking(false);
            }}
          >
            {showMap ? 'Hide map' : 'Show map'}
          </button>
          <div className="text-xs">
            <a className={link} href="https://www.geoapify.com/" target="_blank" rel="noreferrer">
              Powered by Geoapify
            </a>{' '}
            ·{' '}
            <a
              className={link}
              href="https://www.openstreetmap.org/copyright"
              target="_blank"
              rel="noreferrer"
            >
              © OpenStreetMap contributors
            </a>{' '}
            ·{' '}
            <a className={link} href="https://vdyut.in/map-feed" target="_blank" rel="noreferrer">
              VDYUT
            </a>
          </div>
        </div>
      </div>
      {submitted && search.isError && !search.isFetching && (
        <p role="alert" className="text-sm text-rose-700 dark:text-rose-300">
          {extractErrorMessage(search.error)} You can still search host stations.
        </p>
      )}
      {data?.warnings.map((w) => (
        <p role="status" className="text-sm text-amber-800 dark:text-amber-300" key={w}>
          {w}
        </p>
      ))}
      {data && data.stations.length > 0 && (
        <div className="flex flex-wrap gap-3 items-center text-sm">
          <input
            className={field + ' flex-1'}
            type="search"
            aria-label="Filter public chargers"
            placeholder="Operator, name or area"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <select
            aria-label="Sort public chargers"
            className={field}
            value={byPrice ? 'price' : 'distance'}
            onChange={(e) => setByPrice(e.target.value === 'price')}
          >
            <option value="distance">Nearest first</option>
            <option value="price">Lowest known price</option>
          </select>
          <label className="inline-flex gap-2 items-center">
            <input
              type="checkbox"
              checked={available}
              onChange={(e) => setAvailable(e.target.checked)}
              className="accent-emerald-600"
            />{' '}
            Free ports confirmed
          </label>
        </div>
      )}
      {picking && (
        <p role="status" className="font-semibold">
          Tap the map to choose your search centre.
        </p>
      )}
      {showMap && <PublicMap rows={rows} center={center} select={choose} picking={picking} />}
      {data && (
        <div className="space-y-3">
          <p role="status" className="text-sm">
            {rows.length
              ? rows.length +
                ' public ' +
                (rows.length === 1 ? 'station' : 'stations') +
                ' within ' +
                radius +
                ' km'
              : !data.stations.length
                ? 'No listings from the responding sources here. Widen the radius or try an operator below.'
                : available
                  ? 'No confirmed free ports match. Uncheck the filter to include stations with unknown availability.'
                  : 'No matches. Clear the name or operator filter.'}
            {data.stations.length >= data.directory_limit &&
              ' The directory returns up to ' + data.directory_limit + ' locations per search.'}
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {rows.map((p) => (
              <article
                key={p.id}
                className="flex flex-col gap-3 rounded-2xl border border-emerald-800/20 dark:border-emerald-800/70 bg-white dark:bg-[#072217] p-5 min-w-0 break-words"
              >
                <div className="flex flex-wrap justify-between gap-2 text-xs font-semibold text-teal-700 dark:text-teal-300">
                  <span>{p.source} · Public network</span>
                  <span>{p.distance_km.toFixed(2)} km</span>
                </div>
                <div>
                  <h3 className="font-bold text-lg">{p.name}</h3>
                  {p.operator && p.operator !== p.name && <p className="text-sm">{p.operator}</p>}
                  <p className="text-sm text-slate-600 dark:text-slate-300">
                    {p.address || p.lat.toFixed(5) + ', ' + p.lon.toFixed(5)}
                  </p>
                </div>
                <div className="text-sm space-y-1">
                  <div
                    className={
                      fresh(p, now) && !!p.free
                        ? 'font-bold text-emerald-700 dark:text-emerald-300'
                        : 'font-medium'
                    }
                  >
                    {status(p, now)}
                  </div>
                  {p.checked_at && (
                    <p className="text-xs">
                      Operator update{' '}
                      {new Date(p.checked_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })} IST
                      {!fresh(p, now) && ' · Refresh to check again'}
                    </p>
                  )}
                  <p>
                    {p.price == null ? 'Price unknown' : '₹' + p.price.toFixed(2) + '/kWh incl. GST'}
                    {p.connector && ' · ' + p.connector}
                    {p.power && ' · Up to ' + p.power + ' kW'}
                  </p>
                  {p.hours && <p className="text-xs">Listed hours · {p.hours}</p>}
                </div>
                <a
                  className="flex gap-2 mt-auto justify-center items-center border border-emerald-600 rounded-xl py-2 text-emerald-700 dark:text-emerald-300 text-sm font-semibold"
                  target="_blank"
                  rel="noreferrer"
                  href={directions(p)}
                >
                  <Navigation size={15} /> Directions <ExternalLink size={14} />
                </a>
              </article>
            ))}
          </div>
        </div>
      )}
      <div className="text-sm space-y-2 rounded-xl p-4 bg-emerald-600/5">
        <h3 className="font-bold">Check with the network</h3>
        <p>
          Directory coverage varies. Only VDYUT reports port status here. Check other networks for current
          prices and availability.
        </p>
        <div className="flex flex-wrap gap-4">
          <a target="_blank" rel="noreferrer" className={link} href="https://www.tatapower.com/ezcharge">
            Tata Power EZ Charge ↗
          </a>
          <a
            target="_blank"
            rel="noreferrer"
            className={link}
            href="https://www.atherenergy.com/blog/how-to-find-ather-electric-scooter-charging-stations-in-your-city"
          >
            Ather Grid guide ↗
          </a>
          <a target="_blank" rel="noreferrer" className={link} href="https://www.statiq.in/">
            Statiq ↗
          </a>
        </div>
        {local && (
          <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
            <span>Davanagere operator pages outside the search filters</span>
            <a
              className={link}
              target="_blank"
              rel="noreferrer"
              href="https://www.statiq.in/ka-davanagere-kk-plaza-ev-charging-station-id-14604"
            >
              KK Plaza ↗
            </a>
            <a
              className={link}
              target="_blank"
              rel="noreferrer"
              href="https://www.statiq.in/m-m-mahanth-motors-charging-station-ev-charging-station-id-4841"
            >
              Mahanth Motors ↗
            </a>
          </div>
        )}
      </div>
    </section>
  );
}
