import { useEffect, useRef, useState } from 'react';
import { ArrowDownUp, Crosshair, MapPin, X } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { ChargingStation } from '../types';
import { Place, Road, MapView, home } from './MapView';
type Key = 'start' | 'end';
export const stationPlace = (s: ChargingStation): Place => ({
  lat: Number(s.latitude),
  lon: Number(s.longitude),
  label: s.address_masked
    ? s.approx_area + ', ' + s.city + ' (approximate area)'
    : s.name + ', ' + s.city,
});
export let lastCenter: Place = home;
export function rememberCenter(p: Place) {
  lastCenter = p;
}
const action =
  'inline-flex items-center justify-center rounded-lg p-2 hover:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300';
const coords = (p: Place) => ({ lat: p.lat, lon: p.lon });

export const emptyStations: ChargingStation[] = [];
export function PlaceField({
  label,
  value,
  near,
  select,
  choose,
  onText,
  stations = emptyStations,
}: {
  label: string;
  value?: Place;
  near: Place;
  select: (p?: Place) => void;
  choose: () => void;
  onText?: () => void;
  stations?: ChargingStation[];
}) {
  const [text, setText] = useState(value?.label || '');
  const [active, setActive] = useState(false);
  const [hits, setHits] = useState<Place[]>([]);
  const [notice, setNotice] = useState('');
  const version = useRef(0);
  useEffect(() => {
    if (value) {
      setText(value.label);
      setActive(false);
      setNotice('');
    } else if (!active) setText('');
  }, [value]);
  useEffect(() => {
    if (!active || text.trim().length < 2) {
      setHits([]);
      return;
    }
    const controller = new AbortController();
    const q = text.trim().toLowerCase();
    const local = stations
      .filter((s) => [s.name, s.city, s.approx_area].join(' ').toLowerCase().includes(q))
      .slice(0, 4)
      .map(stationPlace);
    const pair = q.match(/^(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)$/);
    if (pair && Math.abs(+pair[1]) <= 90 && Math.abs(+pair[2]) <= 180) {
      setHits([{ lat: +pair[1], lon: +pair[2], label: q }]);
      setNotice('Confirm this coordinate pair.');
      return;
    }
    const timer = setTimeout(async () => {
      setNotice('Looking up places…');
      try {
        const res = await api.post<Place[]>(
          '/places/search',
          { query: q, near: coords(near) },
          { signal: controller.signal },
        );
        if (!controller.signal.aborted) {
          setHits([...local, ...res.data]);
          setNotice(
            local.length + res.data.length ? '' : 'No matches. Add city or district, or drop a pin.',
          );
        }
      } catch (e) {
        if (!controller.signal.aborted) {
          setHits(local);
          setNotice(extractErrorMessage(e));
        }
      }
    }, 400);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [active, text, near, stations]);
  function accept(p?: Place) {
    version.current++;
    setText(p?.label || '');
    setNotice('');
    setActive(false);
    setHits([]);
    select(p);
  }
  function locate() {
    if (!window.isSecureContext || !navigator.geolocation) {
      setNotice('GPS needs HTTPS or localhost. Use search or a pin.');
      return;
    }
    const v = ++version.current;
    setNotice('Locating…');
    navigator.geolocation.getCurrentPosition(
      (p) => {
        if (version.current !== v) return;
        const gps = { label: 'My location', lat: p.coords.latitude, lon: p.coords.longitude };
        accept(gps);
      },
      () => {
        if (version.current === v) setNotice('GPS unavailable. Allow access or choose a pin.');
      },
      { timeout: 12000, enableHighAccuracy: true },
    );
  }
  return (
    <div className="min-w-0 flex-1">
      <div className="text-xs font-bold mb-1">{label}</div>
      <div className="flex rounded-xl border border-emerald-600/40 bg-white dark:bg-[#04140e] p-1">
        <input
          aria-label={label}
          value={text}
          className="min-w-0 flex-1 text-sm bg-transparent px-2"
          placeholder="Locality, landmark or PIN code"
          maxLength={200}
          onChange={(e) => {
            version.current++;
            setText(e.target.value);
            setHits([]);
            setActive(true);
            setNotice('');
            if (value) select(undefined);
            onText?.();
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              if (hits.length === 1) accept(hits[0]);
            }
            if (e.key === 'Escape') accept(value);
          }}
        />
        {text && (
          <button className={action} type="button" title={'Clear ' + label} onClick={() => accept()}>
            <X size={16} />
          </button>
        )}
        <button type="button" className={action} title={'Use GPS for ' + label} onClick={locate}>
          <Crosshair size={17} />
        </button>
        <button type="button" className={action} title={'Drop pin for ' + label} onClick={choose}>
          <MapPin size={17} />
        </button>
      </div>
      <div aria-live="polite" className="text-xs mt-1 text-slate-500 dark:text-slate-300">
        {notice}
      </div>
      {active && hits.length > 0 && (
        <div className="rounded-xl border border-emerald-700/40 max-h-48 overflow-auto">
          {hits.map((p, i) => (
            <button
              type="button"
              className="block w-full p-2 text-left hover:bg-emerald-500/15 text-sm"
              key={i}
              onClick={() => accept(p)}
            >
              {p.label} {p.precision && <small className="opacity-70"> · {p.precision}</small>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export function Travel({
  stations,
  center,
  onCenter,
  onBook,
  radius,
  destination,
  host,
  onHost,
  pickFirst,
  initial,
}: {
  stations: ChargingStation[];
  center: Place;
  onCenter: (p: Place) => void;
  onBook?: (s: ChargingStation) => void;
  radius?: number;
  destination?: Place;
  pickFirst?: boolean;
  initial?: Place;
  host?: boolean;
  onHost?: (p?: Place) => void;
}) {
  const [a, setA] = useState<Place | undefined>(
    initial || (!host && center !== home ? center : undefined),
  );
  const [b, setB] = useState<Place | undefined>(destination);
  const [pick, setPick] = useState<Key | undefined>(host || pickFirst ? 'start' : undefined);
  const [focus, setFocus] = useState(destination || center);
  const [road, setRoad] = useState<Road>();
  const [message, setMessage] = useState('');
  const pending = useRef({ start: 0, end: 0, route: 0 });
  useEffect(() => {
    setFocus(center);
    if (!host && center !== home && center !== a && center !== b) {
      pending.current.route++;
      pending.current.start++;
      setRoad(undefined);
      setMessage('');
      setA(center);
    }
  }, [center]);
  useEffect(() => {
    if (destination) assign('end', destination);
  }, [destination]);
  function assign(k: Key, p?: Place) {
    pending.current[k]++;
    pending.current.route++;
    setRoad(undefined);
    setMessage('');
    setPick(host ? 'start' : undefined);
    if (k === 'start') {
      setA(p);
      if (p) onCenter(p);
      onHost?.(p);
    } else {
      setB(p);
      if (p) onCenter(p);
    }
    if (p) setFocus(p);
    if (k === 'start' && host && p?.label === 'My location') {
      const v = pending.current.start;
      api
        .post<Place | null>('/places/reverse', coords(p))
        .then((r) => {
          if (r.data && pending.current.start === v) {
            setA(r.data);
            onHost?.(r.data);
          }
        })
        .catch(() => setMessage('Pin saved. Enter the address manually.'));
    }
  }
  async function pin(p: Place, k: Key) {
    assign(k, p);
    const v = pending.current[k];
    try {
      const r = await api.post<Place | null>('/places/reverse', coords(p));
      if (pending.current[k] === v && r.data) {
        if (k === 'start') setA(r.data);
        else setB(r.data);
        if (host) onHost?.(r.data);
      }
    } catch {
      /* The pin remains valid without address lookup. */
    }
  }
  async function route() {
    if (!a || !b) return;
    if (a.lat === b.lat && a.lon === b.lon) {
      setMessage('Select two different points.');
      return;
    }
    const v = ++pending.current.route;
    setMessage('Finding a driving route…');
    setRoad(undefined);
    try {
      const r = await api.post<Road>('/places/route', { start: coords(a), end: coords(b) });
      if (v === pending.current.route) {
        setRoad(r.data);
        setMessage('');
      }
    } catch (e) {
      if (v === pending.current.route) setMessage(extractErrorMessage(e));
    }
  }
  return (
    <section className="rounded-2xl border border-emerald-700/30 bg-white dark:bg-[#072217] p-4 space-y-3 min-w-0">
      <h2 className="font-bold">{host ? 'Confirm charger location' : 'Plan a drive'}</h2>
      <div className="flex flex-col gap-2 md:flex-row items-start">
        <PlaceField
          label={host ? 'Charger pin' : 'From'}
          value={a}
          select={(p) => assign('start', p)}
          near={center}
          stations={stations}
          choose={() => setPick('start')}
        />
        {!host && (
          <>
            <button
              type="button"
              className={action + ' md:mt-6'}
              title="Swap places"
              onClick={() => {
                assign('start', b);
                assign('end', a);
              }}
            >
              <ArrowDownUp size={17} />
            </button>
            <PlaceField
              label="To"
              value={b}
              select={(p) => assign('end', p)}
              near={center}
              stations={stations}
              choose={() => setPick('end')}
            />
            <button
              type="button"
              disabled={!a || !b}
              className="md:mt-5 py-3 px-4 rounded-xl bg-emerald-600 text-white text-sm font-semibold disabled:opacity-50"
              onClick={route}
            >
              {road ? 'Recalculate' : 'Find route'}
            </button>
          </>
        )}
      </div>
      <p className="text-xs text-slate-500 dark:text-slate-300">
        {pick
          ? 'Tap the map to place ' +
            (host ? 'your charger' : pick === 'start' ? 'the starting pin' : 'the destination pin') +
            '.'
          : 'Search, use GPS or choose the pin icon. Drag markers to adjust.'}{' '}
        {host && a && a.lat.toFixed(6) + ', ' + a.lon.toFixed(6)}
      </p>
      <div role="status" className="text-sm text-emerald-700 dark:text-emerald-300">
        {message}
        {road && (
          <strong>
            {(road.metres / 1000).toFixed(2)} km by road · about {Math.ceil(road.seconds / 60)} min
          </strong>
        )}
      </div>
      <MapView
        stations={stations}
        start={a}
        end={b}
        route={road}
        center={focus}
        radiusKm={radius}
        onSelectStation={onBook}
        onRoute={(s) => assign('end', stationPlace(s))}
        pick={pick}
        onPick={pin}
        host={host}
      />
      {road && (
        <details>
          <summary className="cursor-pointer text-sm font-semibold">Driving instructions</summary>
          <ol className="list-decimal pl-5 text-sm">
            {road.steps.map((step, i) => (
              <li key={i}>{step}</li>
            ))}
          </ol>
        </details>
      )}
      <div className="flex justify-between gap-2 text-xs">
        <a href="https://www.geoapify.com/" target="_blank" rel="noreferrer">
          Powered by Geoapify
        </a>
        {a && b && (
          <a
            className="underline"
            href={
              'https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=' +
              encodeURIComponent(a.lat + ',' + a.lon + ';' + b.lat + ',' + b.lon)
            }
            target="_blank"
            rel="noreferrer"
          >
            Open both pins in OpenStreetMap ↗
          </a>
        )}
      </div>
    </section>
  );
}
