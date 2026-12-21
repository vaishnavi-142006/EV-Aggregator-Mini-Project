import React, { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Search, Map as MapIcon, List, LocateFixed, RefreshCw, SlidersHorizontal } from 'lucide-react';
import { favoriteApi, stationApi } from '../../services/endpoints';
import { ChargingStation } from '../../types';
import { PublicChargers } from '../../components/PublicChargers';
import { StationCard } from '../../components/StationCard';
import { home, Place } from '../../components/MapView';
import {
  Travel,
  emptyStations,
  PlaceField,
  stationPlace,
  rememberCenter,
  lastCenter,
} from '../../components/Travel';
import { EmptyState, LoadingSkeleton } from '../../components/UIPrimitives';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';

const DAVANAGERE = { lat: 14.4644, lon: 75.9218 };

export const StationDiscoveryPage: React.FC<{
  defaultView?: 'list' | 'map';
  favoritesOnly?: boolean;
  publicFirst?: boolean;
}> = ({ defaultView = 'list', favoritesOnly = false, publicFirst = false }) => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();

  const [external, setExternal] = useState(publicFirst);
  React.useEffect(() => setExternal(publicFirst && !favoritesOnly), [publicFirst, favoritesOnly, defaultView]);
  const [viewMode, setViewMode] = useState<'list' | 'map'>(defaultView);
  const [coords, setCoords] = useState<Place>(lastCenter);
  const [destination, setDestination] = useState<Place>();
  const [marked, setMarked] = useState(false);
  const center = (p: Place) => {
    setCoords(p);
    rememberCenter(p);
    setFilters((f) => ({ ...f, query: '' }));
  };
  const directions = (s: ChargingStation) => {
    setDestination(stationPlace(s));
    setViewMode('map');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };
  const [filters, setFilters] = useState({
    query: searchParams.get('q') || '',
    radius_km: 100,
    max_price: '',
    min_power: '',
    current_type: '',
    connector_type: '',
    vehicle_category: '',
    availability_status: '',
    min_rating: '',
    verified_only: false,
    solar_only: false,
    sort_by: 'nearest',
  });

  const {
    data: stations,
    isLoading,
    isError,
    refetch,
  } = useQuery<ChargingStation[]>({
    enabled: !external,
    queryKey: ['stations', user?.id, favoritesOnly, coords, filters],
    queryFn: () =>
      favoritesOnly
        ? favoriteApi.list()
        : stationApi.discover({
            lat: coords.lat,
            lon: coords.lon,
            radius_km: filters.radius_km || undefined,
            query: filters.query || undefined,
            max_price: filters.max_price || undefined,
            min_power: Number(filters.min_power) > 0 ? filters.min_power : undefined,
            current_type: filters.current_type || undefined,
            connector_type: filters.connector_type || undefined,
            vehicle_category: filters.vehicle_category || undefined,
            availability_status: filters.availability_status || undefined,
            min_rating: filters.min_rating || undefined,
            verified_only: filters.verified_only,
            solar_only: filters.solar_only,
            sort_by: filters.sort_by,
          }),
  });

  React.useEffect(() => {
    const id = Number(searchParams.get('station'));
    if (!id || external) return;
    let active = true;
    stationApi
      .detail(id)
      .then((s: ChargingStation) => {
        if (active) directions(s);
      })
      .catch(() => {
        if (active) showToast('Station unavailable', 'error');
      });
    return () => {
      active = false;
    };
  }, [searchParams, external]);
  const detectLocation = () => {
    if (!window.isSecureContext || !navigator.geolocation) {
      showToast('GPS needs HTTPS or localhost. Select a pin instead.', 'info');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        center({ lat: pos.coords.latitude, lon: pos.coords.longitude, label: 'My location' });
        showToast('Updated map center to your current GPS location.', 'success');
      },
      () => {
        showToast('GPS unavailable. Keep your selected area or choose a pin.', 'info');
      },
    );
  };

  const handleToggleFavorite = async (stationId: number) => {
    if (!user) {
      navigate('/login');
      return;
    }
    try {
      const res = await favoriteApi.toggle(stationId);
      showToast(res.is_favorite ? 'Added to favorites' : 'Removed from favorites', 'success');
      queryClient.invalidateQueries({ queryKey: ['stations'] });
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const handleBook = (s: ChargingStation) => {
    if (!user) {
      navigate(`/login?next=/user/book/${s.id}`);
      return;
    }
    navigate(`/user/book/${s.id}`);
  };

  const sources = !favoritesOnly && (
    <div role="group" aria-label="Charger source" className="inline-flex rounded-xl bg-emerald-600/10 p-1">
      {['Host stations', 'Public networks'].map((label, index) => (
        <button
          key={label}
          type="button"
          aria-pressed={external === Boolean(index)}
          onClick={() => setExternal(Boolean(index))}
          className={'px-3 py-2 rounded-lg text-sm font-semibold ' + (external === Boolean(index)
            ? 'bg-emerald-700 text-white'
            : 'text-emerald-800 dark:text-emerald-200')}
        >
          {label}
        </button>
      ))}
    </div>
  );

  if (external) {
    return (
      <div className="space-y-6">
        {sources}
        <h1 className="text-2xl font-bold">Public charging networks</h1>
        <PublicChargers center={coords} onCenter={center} userId={user?.id} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {sources}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            {favoritesOnly ? 'My Favorite Chargers' : 'Charging Station Discovery & Interactive Map'}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Find charging stations across Karnataka. Demo stations use fictional data. Private host addresses
            remain masked until booking approval.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={detectLocation}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 text-xs font-semibold text-slate-700 dark:text-emerald-200 flex items-center gap-1.5 hover:bg-emerald-50 dark:hover:bg-emerald-900/40"
          >
            <LocateFixed className="w-4 h-4 text-emerald-500" /> Use My GPS
          </button>
          <button
            type="button"
            onClick={() => refetch()}
            className="p-2 rounded-xl border border-slate-200 dark:border-emerald-800 text-slate-700 dark:text-emerald-200 hover:bg-emerald-50 dark:hover:bg-emerald-900/40"
            title="Refresh availability"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
          <div className="inline-flex rounded-xl border border-slate-200 dark:border-emerald-800 p-0.5 bg-white dark:bg-emerald-950/60">
            <button
              type="button"
              onClick={() => setViewMode('list')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1 ${
                viewMode === 'list' ? 'bg-emerald-600 text-white' : 'text-slate-600 dark:text-slate-300'
              }`}
            >
              <List className="w-3.5 h-3.5" /> List
            </button>
            <button
              type="button"
              onClick={() => setViewMode('map')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1 ${
                viewMode === 'map' ? 'bg-emerald-600 text-white' : 'text-slate-600 dark:text-slate-300'
              }`}
            >
              <MapIcon className="w-3.5 h-3.5" /> Map
            </button>
          </div>
        </div>
      </div>

      {!favoritesOnly && (
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4 space-y-3">
          {viewMode === 'list' && (
            <PlaceField
              label="Find chargers near"
              value={coords === home ? undefined : coords}
              near={coords}
              stations={stations}
              select={(p) => center(p || home)}
              choose={() => {
                setViewMode('map');
                setMarked(true);
              }}
            />
          )}
          <p className="text-xs text-slate-500">
            Nearby distances are straight-line estimates from {coords.label}. Private sites use approximate
            pins.
          </p>
          <div className="flex items-center gap-2 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
            <SlidersHorizontal className="w-4 h-4" /> Discovery Filters &amp; Sorting
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
            <div className="relative lg:col-span-2">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="text"
                value={filters.query}
                onChange={(e) => setFilters({ ...filters, query: e.target.value })}
                placeholder="Filter listed stations by name or area"
                className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
            </div>

            <select
              value={filters.current_type}
              onChange={(e) => setFilters({ ...filters, current_type: e.target.value })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
            >
              <option value="">AC &amp; DC</option>
              <option value="AC">AC Charging</option>
              <option value="DC">DC Fast</option>
            </select>

            <select
              value={filters.connector_type}
              onChange={(e) => setFilters({ ...filters, connector_type: e.target.value })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
            >
              <option value="">All Connectors</option>
              <option value="Type 2">Type 2</option>
              <option value="CCS2">CCS2</option>
              <option value="Bharat AC-001">Bharat AC-001</option>
              <option value="3-Pin 16A">3-Pin 16A</option>
            </select>

            <select
              value={filters.vehicle_category}
              onChange={(e) => setFilters({ ...filters, vehicle_category: e.target.value })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
            >
              <option value="">All EV Types</option>
              <option value="car">Electric Car</option>
              <option value="scooter">Electric Scooter</option>
              <option value="motorcycle">Electric Motorcycle</option>
              <option value="three_wheeler">Three-Wheeler</option>
              <option value="commercial">Commercial EV</option>
            </select>

            <select
              value={filters.sort_by}
              onChange={(e) => setFilters({ ...filters, sort_by: e.target.value })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
            >
              <option value="nearest">Sort: Nearest</option>
              <option value="cheapest">Sort: Cheapest</option>
              <option value="fastest">Sort: Fastest</option>
              <option value="highest_rated">Sort: Highest Rated</option>
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-700 dark:text-slate-300 pt-1">
            <label className="inline-flex items-center gap-1.5">
              <span>Max ₹/kWh:</span>
              <input
                type="number"
                value={filters.max_price}
                onChange={(e) => setFilters({ ...filters, max_price: e.target.value })}
                placeholder="Any"
                className="w-20 px-2 py-1 rounded-lg border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60"
              />
            </label>
            <label className="inline-flex items-center gap-1.5">
              <span>Min power (kW)</span>
              <input
                type="number"
                inputMode="decimal"
                step="any"
                min="0.01"
                list="charger-power-options"
                aria-label="Minimum power in kW"
                placeholder="Any"
                value={filters.min_power}
                onChange={(e) => setFilters({ ...filters, min_power: e.target.value })}
                className="w-24 px-2 py-1 rounded-lg border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60"
              />
              <datalist id="charger-power-options">
                {[3.3, 7.4, 11, 22, 50, 100].map((n) => (
                  <option key={n} value={n} />
                ))}
              </datalist>
            </label>
            <label className="inline-flex items-center gap-1.5">
              <span>Radius (km):</span>
              <select
                value={filters.radius_km}
                onChange={(e) => setFilters({ ...filters, radius_km: Number(e.target.value) })}
                className="px-2 py-1 rounded-lg border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60"
              >
                {[1, 2, 5, 10, 50].map((n) => (
                  <option key={n} value={n}>
                    {n} km
                  </option>
                ))}
                <option value={25}>25 km</option>
                <option value={100}>100 km</option>
                <option value={450}>All Karnataka (450 km)</option>
              </select>
            </label>
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={filters.solar_only}
                onChange={(e) => setFilters({ ...filters, solar_only: e.target.checked })}
                className="accent-emerald-500"
              />
              Solar Powered Only
            </label>
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={filters.verified_only}
                onChange={(e) => setFilters({ ...filters, verified_only: e.target.checked })}
                className="accent-emerald-500"
              />
              Verified Hosts Only (hide demos)
            </label>
          </div>
        </div>
      )}

      {isError && (
        <p role="alert" className="text-rose-500">
          Station search failed.{' '}
          <button onClick={() => refetch()} className="underline">
            Try again
          </button>
        </p>
      )}
      {viewMode === 'map' ? (
        <>
          <Travel
            stations={stations || emptyStations}
            center={coords}
            radius={filters.radius_km}
            onCenter={center}
            onBook={handleBook}
            destination={destination}
            pickFirst={marked}
          />
          {!isLoading && !isError && !stations?.length && (
            <p className="text-sm">No stations matched. You can still plan a drive.</p>
          )}
        </>
      ) : isLoading ? (
        <LoadingSkeleton count={3} height="h-44" />
      ) : !stations?.length ? (
        <EmptyState
          title="No matching charging stations"
          description={filters.verified_only
            ? 'Verified Hosts Only hides all demo stations, even for approved hosts. Clear it or widen the radius.'
            : 'Try widening the radius or clearing filters.'}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {stations.map((s) => (
            <StationCard
              key={s.id}
              station={s}
              showFavorite={user?.role === 'ev_user'}
              onToggleFavorite={handleToggleFavorite}
              onBook={handleBook}
              onDirections={directions}
            />
          ))}
        </div>
      )}
    </div>
  );
};
