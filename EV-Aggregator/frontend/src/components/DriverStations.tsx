import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useAuth } from '../context/AuthContext';
import { stationApi } from '../services/endpoints';
import type { ChargingStation } from '../types';
import { StatusBadge } from './UIPrimitives';
import { StationBadge } from './StationBadge';

export function DriverStations() {
  const { user } = useAuth();
  const [filter, setFilter] = useState('');
  // Use discovery's publication rules without the top-three limit or a remembered map radius.
  const { data, isLoading, isFetching, isError, refetch } = useQuery<ChargingStation[]>({
    queryKey: ['stations', user?.id, 'directory'],
    queryFn: () => stationApi.discover({}),
    refetchOnWindowFocus: true,
  });
  const needle = filter.trim().toLowerCase();
  const rows = data?.filter((s) => [s.name, s.city, s.approx_area]
    .some((text) => text.toLowerCase().includes(needle)));
  return (
    <section aria-label="All host stations" className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-bold">All host stations {rows && '(' + rows.length + ')'}</h2>
        <button type="button" disabled={isFetching} onClick={() => refetch()} className="text-sm font-semibold underline">
          {isFetching ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>
      <p className="text-sm text-slate-600 dark:text-slate-300">
        Browse all published listings. Check connector compatibility and available slots before booking.
      </p>
      <input aria-label="Search all host stations" value={filter} onChange={(e) => setFilter(e.target.value)}
        placeholder="Station name, city or locality"
        className="w-full rounded-xl p-3 text-sm bg-slate-50 dark:bg-emerald-950/60 border border-slate-200 dark:border-emerald-800" />
      {isError && <p role="alert" className="text-sm">Could not refresh stations. Try Refresh again.</p>}
      {isLoading && <p>Loading stations…</p>}
      {!isError && rows?.length === 0 && <p>{needle ? 'No matching station. Try another name or area.' : 'No published host stations yet.'}</p>}
      <div className="max-h-80 overflow-y-auto divide-y divide-slate-200 dark:divide-emerald-900/60">
        {rows?.map((s) => (
          <div key={s.id} className="flex justify-between flex-wrap gap-2 py-3 items-center text-sm">
            <div className="min-w-0 break-words">
              <div className="flex flex-wrap gap-2 items-center"><strong>{s.name}</strong> <StationBadge station={s} /></div>
              <p className="mt-1">{s.approx_area}, {s.city} · ₹{s.price_per_kwh}/kWh</p>
              <p className="text-xs mt-1">{s.connectors.map((c) => c.connector_type).join(' · ')}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={s.availability_status} />
              {['available', 'busy'].includes(s.availability_status) &&
                s.connectors.some((c) => ['available', 'busy'].includes(c.status)) && (
                <Link className="font-semibold text-emerald-700 dark:text-emerald-400" to={'/user/book/' + s.id}>Check slots</Link>
              )}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
