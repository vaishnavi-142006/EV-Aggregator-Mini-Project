import { useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { stationApi } from '../services/endpoints';
import { extractErrorMessage } from '../services/api';
import type { ChargingStation } from '../types';
import { StatusBadge } from './UIPrimitives';

export const refreshListings = (client: QueryClient, readBack = false) => {
  for (const key of [
    'host-stations', 'stations', 'host-dashboard', 'user-dashboard',
    'admin-dashboard', 'admin-stations', 'admin-users', 'admin-vers',
  ]) {
    if (key === 'host-stations' && readBack) continue;
    void client.invalidateQueries({ queryKey: [key] });
  }
};

export function useMyStations() {
  const { user } = useAuth();
  return useQuery<ChargingStation[]>({
    queryKey: ['host-stations', user?.id],
    enabled: user?.role === 'charging_host',
    queryFn: async () => {
      const result = await stationApi.hostMine();
      if (!Array.isArray(result)) throw new Error('The server returned an invalid station list.');
      if (user?.host_id != null && result.some((s) => s.host_id !== user.host_id))
        throw new Error('The host account changed. Sign in again to load your chargers.');
      return result;
    },
    staleTime: 4000,
    refetchOnWindowFocus: true,
    retry: 1,
  });
}

export function LoadFailure({ error, retry }: { error: unknown; retry: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-amber-500/40 p-4 text-sm">
      <strong>Could not load your chargers.</strong> {extractErrorMessage(error)}
      <p className="mt-1">Check this list before registering another station.</p>
      <button type="button" onClick={retry} className="mt-2 font-semibold underline">Retry loading chargers</button>
    </div>
  );
}

export function HostStationList({ verification }: { verification?: string }) {
  const { user } = useAuth();
  const client = useQueryClient();
  const { data, error, isFetching, refetch } = useMyStations();
  return (
    <section aria-label="My charging stations" className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-bold">My charging stations {data && '(' + data.length + ')'}</h2>
        <div className="flex gap-4 text-sm font-semibold text-emerald-700 dark:text-emerald-400">
          <button type="button" disabled={isFetching} onClick={() => refreshListings(client)}>{isFetching ? 'Refreshing…' : 'Refresh'}</button>
          <Link to="/host/chargers">Manage chargers</Link>
        </div>
      </div>
      {user?.host_id != null && <p className="text-xs text-slate-500 dark:text-slate-400">Host #{user.host_id}</p>}
      {error && <LoadFailure error={error} retry={refetch} />}
      {!error && data?.length === 0 && (
        <div className="text-sm">
          <p>No station is linked to this host yet. Register the charger with its location, connector and tariff.</p>
          <Link to="/host/chargers/new" className="mt-3 inline-block rounded-lg bg-emerald-700 px-4 py-2 text-white font-semibold">Register your first station</Link>
        </div>
      )}
      <div className="divide-y divide-slate-200 dark:divide-emerald-800/60 max-h-80 overflow-y-auto">
        {data?.map((s) => (
          <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
            <div className="min-w-0 break-words">
              <p className="font-semibold">{s.name} <span className="font-normal">#{s.id}</span></p>
              <p>{s.approx_area}, {s.city} · {s.power_rating_kw} kW · ₹{s.price_per_kwh}/kWh</p>
              <p className="text-xs mt-1">
                {!s.is_active ? 'Listing disabled by admin' :
                  !verification ? 'Check host verification' :
                  verification !== 'approved' ? 'Hidden from drivers until host approval' :
                  s.is_demo_sample ? 'Demo listing · hidden by the verified-only filter' :
                  'Listed in Find Chargers'}
              </p>
            </div>
            <StatusBadge status={s.availability_status} />
          </div>
        ))}
      </div>
    </section>
  );
}
